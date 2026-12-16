"""Loopback video, sound and input for one game window owned by the Windows launcher."""

import argparse
import asyncio
from contextlib import suppress
import ctypes
from ctypes import wintypes
from http import HTTPStatus
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

from websockets.asyncio.server import serve

from browser_local import LocalGame, connect_emulator, local_listener
from game_links import PACKAGE, document, recent_photo, resume_game, take_link
import offline_profile
from window_frames import WindowFrames, stream_window

GAME_WINDOW = re.compile(rb"\bjp\.furyu\.tologra(?=[/\s}]|$)")
GAME_ERROR = re.compile(rb"Application (?:Error|Not Responding):\s*jp\.furyu\.tologra\b")
MENU_LOG = re.compile(rb"I/GrvMenu\s*\(\s*([0-9]{1,9})\): (offline-shop|offline-items|online-shop|online-items|offline-transfer)")


class GameWindowBridge(LocalGame):
    def __init__(self, args, port):
        super().__init__(args, port)
        self.assets = {}
        try:
            self.frames = WindowFrames()
        except (OSError, TypeError):
            self.frames = None
        self.visible = False
        self.offline = None
        self.photo_task = self.window_marker = None
        self.pending_inventory = False
        self.adb = self.serial = None
        self.locale = "en"
        self.message = "Opening the game…"
        self.notice = b"S" + self.message.encode("utf-8")

    def request(self, connection, request):
        if request.path not in ("/play", "/status"):
            return self.reply(HTTPStatus.NOT_FOUND)
        return super().request(connection, request)

    def stream_frames(self, emulator):
        if self.frames:
            stream_window(self, emulator)
        else:
            super().stream_frames(emulator)

    def publish_frame(self, width, height, frame):
        if self.visible:
            super().publish_frame(width, height, frame)

    def publish_audio(self, pcm):
        if self.visible:
            super().publish_audio(pcm)

    async def show_document(self, link, locale):
        try:
            page = await asyncio.to_thread(document, self.args.state, link, locale)
        except ValueError:
            return
        packet = b"L" + json.dumps(page, ensure_ascii=False).encode("utf-8")
        for viewer in self.viewers:
            viewer.document = packet
            viewer.update.set()

    async def external_action(self):
        action = await asyncio.to_thread(take_link, self.adb, self.serial)
        if action is None:
            return False
        if isinstance(action, str):
            await self.show_document(action, self.locale)
        elif len(self.viewers) == 1:
            viewer = next(iter(self.viewers))
            if action:
                # The card is already composed by the game. Keep it separate
                # from the video stream and out of the web client and disk.
                viewer.document = b"C" + action
                viewer.update.set()
            else:
                self.post_menu_message(viewer, b"L", title="Share photo card",
                                       text="The card image was unavailable. Return to Card Details and try Share again.")
        return True

    @staticmethod
    def post_menu_message(viewer, prefix, **fields):
        viewer.document = prefix + json.dumps(fields, ensure_ascii=False).encode("utf-8")
        viewer.update.set()

    def shop_notice(self, viewer, text):
        self.post_menu_message(viewer, b"L", title="Item Shop" if self.locale == "en" else "アイテムショップ", text=text)

    async def offline_shop_data(self, event):
        if event == "offline-items":
            return {"counts": await asyncio.to_thread(offline_profile.shop_inventory, self.adb, self.serial)}
        directory = self.args.state / "offline-device"
        balance = await asyncio.to_thread(offline_profile.gem_balance, self.adb, self.serial, directory)
        return {"balance": balance, "infinite": offline_profile.infinite_gems(directory) is True}

    async def menu_event(self, pid, event):
        if not self.visible or len(self.viewers) != 1 or self.offline is None:
            return
        if event not in (("offline-shop", "offline-items", "offline-transfer") if self.offline else ("online-shop", "online-items")):
            return
        viewer = next(iter(self.viewers))
        try:
            if not pid or await asyncio.to_thread(game_pid, self.adb, self.serial) != pid:
                return
            data = {}
            if event == "offline-transfer":
                await asyncio.to_thread(offline_profile.check_device, self.adb, self.serial)
                english = self.locale == "en"
                self.post_menu_message(viewer, b"L", title="Transfer Data" if english else "データ引き継ぎ",
                             text="Transfer Data is available only when playing on a server. Your offline save stays on this PC."
                             if english else "データ引き継ぎはオンライン専用です。オフラインのデータはこのPCに保存されます。")
                return
            if self.offline:
                data = await self.offline_shop_data(event)
            else:
                await asyncio.to_thread(offline_profile.check_online_device, self.adb, self.serial)
            if not self.visible or viewer not in self.viewers:
                return
            viewer.shop_pid = pid
            viewer.shop_kind = event
            viewer.shop_token = secrets.token_hex(24)
            self.post_menu_message(viewer, b"M", action=event, token=viewer.shop_token, **data)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            self.shop_notice(viewer, "The game inventory is unavailable. Reopen the shop once the menu has loaded."
                             if self.locale == "en" else "メニューの読み込み後にショップを開き直してください。")

    async def sync_inventory(self):
        if not (self.pending_inventory and self.offline is False and self.visible and len(self.viewers) == 1):
            return
        # Clear before awaiting to retain invalidations arriving during ADB.
        self.pending_inventory = False
        try:
            if not await asyncio.to_thread(game_pid, self.adb, self.serial):
                self.pending_inventory = True
                return
            await asyncio.to_thread(offline_profile.queue_online_refresh, self.adb, self.serial)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            self.pending_inventory = True

    async def capture_photo(self, viewer, marker, revision):
        try:
            await asyncio.to_thread(offline_profile.check_online_device, self.adb, self.serial)
            if not await asyncio.to_thread(game_pid, self.adb, self.serial):
                return
            image = await asyncio.to_thread(recent_photo, self.adb, self.serial, marker)
            if (image and self.viewers == {viewer} and self.visible and self.window_marker == marker
                    and viewer.document is None):
                viewer.document = b"P" + revision.encode("ascii") + image
                viewer.update.set()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            # Leave Share available if a particular build has no private shot.
            return

    async def receive(self, viewer, raw):
        if not isinstance(raw, str) or not any(kind in raw for kind in ('"shop"', '"resume"', '"inventoryChanged"', '"newPhoto"')):
            return await super().receive(viewer, raw)
        try:
            request = json.loads(raw)
        except (ValueError, RecursionError):
            return
        if (isinstance(request, dict) and request.get("type") == "newPhoto"
                and set(request) <= {"type", "revision"}):
            revision = request.get("revision", "")
            if "revision" in request and (not isinstance(revision, str) or not re.fullmatch("[a-f0-9]{32}", revision)):
                return
            # One signal, no client-supplied filename or image. Keep the ADB
            # round trip off the input loop during the capture animation.
            if (self.offline is False and self.visible and self.viewers == {viewer} and self.window_marker
                    and (self.photo_task is None or self.photo_task.done())):
                self.photo_task = asyncio.create_task(self.capture_photo(viewer, self.window_marker, revision))
            return
        if request == {"type": "inventoryChanged"}:
            # Only the owning Windows window, only the connected build and
            # only a signal to re-read the authenticated inventory. No grant.
            if self.offline is False and self.viewers == {viewer}:
                self.pending_inventory = True
            return
        if request == {"type": "resume"}:
            if not self.visible and self.viewers == {viewer} and self.adb and self.serial:
                with suppress(OSError, subprocess.SubprocessError):
                    await asyncio.to_thread(resume_game, self.adb, self.serial)
            return
        if not isinstance(request, dict) or request.get("type") != "shop":
            return
        token = getattr(viewer, "shop_token", None)
        if (not token or request.get("token") != token or not self.visible or viewer not in self.viewers
                or self.offline is None):
            return
        command = request.get("command")
        if command == "close":
            viewer.shop_token = None
            return
        if command not in (("buy", "switch", "infinite") if self.offline else ("refresh",)):
            self.post_menu_message(viewer, b"M", action="error", token=token, error="This option is unavailable in this game mode.")
            return
        if ((command == "buy" and (request.get("id") == 5) != (viewer.shop_kind == "offline-shop"))
                or (command == "infinite" and (viewer.shop_kind != "offline-shop" or request.get("id") != 5
                    or type(request.get("quantity")) is not int or request["quantity"] not in (0, 1)))):
            self.post_menu_message(viewer, b"M", action="error", token=token, error="Reopen the correct shop for this item.")
            return
        try:
            if await asyncio.to_thread(game_pid, self.adb, self.serial) != viewer.shop_pid:
                viewer.shop_token = None
                raise ValueError("The Android game changed. Reopen the shop.")
            if command == "switch":
                target = "offline-items" if viewer.shop_kind == "offline-shop" else "offline-shop"
                data = await self.offline_shop_data(target)
                if viewer.shop_token == token:
                    viewer.shop_kind = target
                    self.post_menu_message(viewer, b"M", action=target, token=token, **data)
            elif command == "infinite":
                result = await asyncio.to_thread(offline_profile.buy, self.adb, self.serial,
                                                 self.args.state / "offline-device", 5, 1,
                                                 infinite=bool(request["quantity"]))
                self.post_menu_message(viewer, b"M", action="gems", token=token, **result)
            elif command == "buy":
                result = await asyncio.to_thread(offline_profile.buy, self.adb, self.serial,
                                                 self.args.state / "offline-device", request.get("id"), request.get("quantity"))
                self.post_menu_message(viewer, b"M", action="purchased", token=token, **result)
            elif command == "refresh":
                await asyncio.to_thread(offline_profile.refresh_online, self.adb, self.serial)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            message = str(error) if isinstance(error, ValueError) else (
                "The game did not confirm the update. Check your balance before trying again."
                if self.locale == "en" else "変更を確認できませんでした。残高をご確認ください。")
            self.post_menu_message(viewer, b"M", action="error", token=token, error=message)

    async def watch_menus(self):
        # A per-stream marker discards pre-existing log entries without clearing
        # Android logs. Both API 23 and 28 emit the PID in the brief format.
        while not self.stop.is_set():
            marker = secrets.token_hex(16)
            command = f"""
set -e
cd /data/data/jp.furyu.tologra
test ! -L files
uid=$(stat -c %u .)
test "$uid" -ge 10000
umask 077
if [ ! -d files ]; then mkdir -m 700 files; chown "$uid:$uid" files; restorecon files; fi
rm -f files/workshop-window
trap 'if [ "$(cat files/workshop-window 2>/dev/null)" = "{marker}" ]; then rm -f files/workshop-window; fi' EXIT
echo {marker} > files/workshop-window
chown "$uid:$uid" files/workshop-window
restorecon files/workshop-window
log -t GrvWindow {marker}
logcat -b main -T 100 -v brief GrvWindow:I GrvMenu:I '*:S'
"""
            process = None
            try:
                process = await asyncio.create_subprocess_exec(
                    self.adb, "-s", self.serial, "shell", command, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                # Retry if an unusually noisy emulator displaced the marker
                # from the tail between the two log commands.
                async with asyncio.timeout(4):
                    while line := await process.stdout.readline():
                        if re.fullmatch(rb"I/GrvWindow\s*\(\s*\d+\): " + marker.encode(), line.strip()):
                            self.window_marker = marker
                            break
                async for raw in process.stdout:
                    match = MENU_LOG.fullmatch(raw.strip())
                    if match:
                        await self.menu_event(int(match[1]), match[2].decode("ascii"))
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
            finally:
                self.window_marker = None
                if process is not None and process.returncode is None:
                    with suppress(ProcessLookupError):
                        process.terminate()
                    await process.wait()
                if process is not None:
                    # The older Android shell can outlive a terminated adb
                    # logcat stream without running its EXIT trap.
                    with suppress(OSError, subprocess.SubprocessError):
                        await asyncio.to_thread(clear_window_marker, self.adb, self.serial, marker)
            await asyncio.sleep(1)

    async def set_visible(self, visible):
        if visible == self.visible:
            return
        self.visible = visible
        if visible:
            self.notice = None
            return
        self.frame = None
        self.status("starting", "The game window is in the background.")
        self.notice = b"B" + self.message.encode("utf-8")
        for viewer in self.viewers:
            viewer.audio.clear()
            viewer.shop_token = None
            viewer.update.set()
        if self.operator:
            points = [dict(point, pressure=0) for point in self.operator.contacts.values()]
            self.operator.contacts.clear()
            self.operator = None
            if points:
                await asyncio.to_thread(self.emulator.touch, points)


def clear_window_marker(adb, serial, marker):
    command = (f'cd /data/data/{PACKAGE} && test ! -L files && '
               f'if [ "$(cat files/workshop-window 2>/dev/null)" = "{marker}" ]; '
               'then rm -f files/workshop-window; fi')
    subprocess.run([adb, "-s", serial, "shell", command], timeout=2, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def emulator_foreground(adb, serial):
    result = subprocess.run([adb, "-s", serial, "shell", "dumpsys", "window", "windows"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=2.5,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        return "unavailable"
    active = re.search(rb"(?m)^\s*mCurrentFocus\s*=([^\r\n]+)", result.stdout)
    if active and GAME_ERROR.search(active[1]):
        return "failed"
    if active and GAME_WINDOW.search(active[1]):
        return "visible"
    if active and any(marker in active[1] for marker in (b"PopupWindow", b"InputMethod")):
        focused_app = re.search(rb"(?m)^\s*mFocusedApp\s*=([^\r\n]+)", result.stdout)
        if focused_app and GAME_WINDOW.search(focused_app[1]):
            return "visible"
    return "hidden"


def game_pid(adb, serial):
    # Android 23's pidof can list unrelated processes, and its ps treats -A
    # as a filter. Android 28 needs -A to include processes outside the shell.
    package_name = PACKAGE.encode("ascii")
    for options in (("-A",), ()):
        result = subprocess.run([adb, "-s", serial, "shell", "ps", *options],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=2.5,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            continue
        rows = [line.split() for line in result.stdout.splitlines()]
        for row in rows:
            if len(row) > 2 and row[-1] == package_name and row[1].isdigit():
                return int(row[1])
        # A filtered or incomplete listing cannot establish that the game is gone.
        if any(len(row) > 2 and row[1] == b"1" and row[2] == b"0" for row in rows):
            return 0
    return None


def game_running(adb, serial):
    pid = game_pid(adb, serial)
    return bool(pid) if pid is not None else None


async def run(args):
    info = json.loads(args.android_ready.read_text(encoding="utf-8-sig"))
    serial, adb = info["serial"], info["adbPath"]
    if serial != f"emulator-{args.emulator_port}" or not Path(adb).is_file():
        raise ValueError("The launcher received a different device than expected.")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    owner = kernel.OpenProcess(0x00100000, False, args.owner)
    if not owner:
        return
    try:
        with local_listener(0) as listener:
            game = GameWindowBridge(args, listener.getsockname()[1])
            game.adb, game.serial = adb, serial
            game.locale = info.get("locale", "en")
            game.offline = info.get("offline") if type(info.get("offline")) is bool else None
            url = f"http://{game.host}"
            game.emulator = await asyncio.to_thread(connect_emulator, info, info["controlPort"], args.emulator_port)
            temporary = args.view_ready.with_suffix(".tmp")
            menus = None
            try:
                async with serve(game.play, sock=listener, process_request=game.request, origins=[url],
                                 max_size=2048, compression=None, close_timeout=1, server_header=None):
                    foreground = await asyncio.to_thread(emulator_foreground, adb, serial)
                    await game.set_visible(foreground == "visible")
                    seen = game.visible
                    game.start_stream(game.stream_frames)
                    if game.offline is not None:
                        menus = asyncio.create_task(game.watch_menus())
                    temporary.write_text(json.dumps({"url": url}), encoding="utf-8")
                    os.replace(temporary, args.view_ready)
                    missing = 0
                    dead = 0
                    polls_since_process_check = 0
                    while (not game.stop.is_set() and not game.stream_failed.is_set() and not args.stop_file.exists()
                           and kernel.WaitForSingleObject(owner, 0) == 258):
                        await asyncio.sleep(0.35)
                        try:
                            foreground = await asyncio.to_thread(emulator_foreground, adb, serial)
                            if foreground == "unavailable":
                                continue
                            if foreground == "failed":
                                print("GRAVURE_GAME_EXITED", file=sys.stderr, flush=True)
                                break
                            visible = foreground == "visible"
                            if seen and not visible and missing in (0, 1, 3):
                                if await game.external_action():
                                    # Do not consume the same Android intent twice.
                                    missing = 4
                            seen = seen or visible
                            await game.set_visible(visible)
                            await game.sync_inventory()
                            missing = 0 if visible else missing + 1
                            polls_since_process_check += 1
                            # Focus can lag behind process death, even while the game appears visible.
                            if missing < 3 and polls_since_process_check < 3:
                                continue
                            polls_since_process_check = 0
                            alive = await asyncio.to_thread(game_running, adb, serial)
                            dead = dead + 1 if alive is False else 0
                            if dead >= 2 and (seen or missing >= 12):
                                print("GRAVURE_GAME_EXITED", file=sys.stderr, flush=True)
                                break
                        except (OSError, subprocess.TimeoutExpired):
                            continue
            finally:
                game.stop.set()
                if menus is not None:
                    menus.cancel()
                    with suppress(asyncio.CancelledError):
                        await menus
                game.emulator.close()
                with suppress(OSError):
                    temporary.unlink(missing_ok=True)
                for thread in game.threads:
                    await asyncio.to_thread(thread.join, 1)
                if game.frames and not any(thread.is_alive() for thread in game.threads):
                    game.frames.close()
    finally:
        kernel.CloseHandle(owner)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--android-ready", type=Path, required=True)
    parser.add_argument("--view-ready", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--owner", type=int, required=True)
    parser.add_argument("--emulator-port", type=int, required=True)
    asyncio.run(run(parser.parse_args()))
