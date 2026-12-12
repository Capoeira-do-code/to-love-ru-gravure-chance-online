"""Play the existing local Android session through a loopback browser."""

import argparse
import asyncio
from collections import deque
from contextlib import suppress
from http import HTTPStatus
from io import BytesIO
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time

from PIL import Image
from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response

from browser_emulator import Emulator


TOOLS = Path(__file__).resolve().parent
ASSETS = {
    "/": ("browser_local.html", "text/html; charset=utf-8"),
    "/browser_local.css": ("browser_local.css", "text/css; charset=utf-8"),
    "/browser_local.js": ("browser_local.js", "text/javascript; charset=utf-8"),
}
LOCAL = "127.0.0.1"
MAX_VIEWERS = 4
KEYS = {"ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Enter", "Backspace", "GoBack"}


def local_listener(port, exclude=()):
    listener = socket.socket()
    try:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind((LOCAL, port))
        if listener.getsockname()[1] in exclude:
            raise OSError("The port is reserved for Android.")
        return listener
    except BaseException:
        listener.close()
        raise


def read_settings(state):
    try:
        settings = json.loads((state / "controller" / "settings.json").read_text(encoding="utf-8-sig"))
        if isinstance(settings, dict):
            return settings
    except (OSError, ValueError):
        pass
    return {}


def connect_emulator(ready, control_port, serial_port):
    pid = ready["emulatorPid"]
    if type(pid) is not int or pid < 1 or ready["controlPort"] != control_port:
        raise ValueError("Android devolvió información de arranque inválida.")
    running = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "avd" / "running"
    for name in (f"pid_{pid}.ini", f"pid_{pid}_info.ini"):
        try:
            info = dict(line.split("=", 1) for line in (running / name).read_text(encoding="utf-8-sig").splitlines()
                        if "=" in line)
        except FileNotFoundError:
            continue
        if info.get("grpc.port") == str(control_port) and info.get("port.serial") == str(serial_port):
            emulator = Emulator(control_port, info["grpc.token"])
            try:
                emulator.ready()
                return emulator
            except BaseException:
                emulator.close()
                raise
    raise OSError("No se encontró el control autenticado del emulador Android.")


class Viewer:
    def __init__(self):
        self.update = asyncio.Event()
        self.last_frame = None
        self.last_notice = None
        self.document = None
        self.audio = deque(maxlen=8)
        self.sound = False
        self.contacts = {}


class LocalGame:
    def __init__(self, args, port):
        self.args = args
        self.host = f"{LOCAL}:{port}"
        self.loop = asyncio.get_running_loop()
        self.stage = "starting"
        self.message = "Preparando el servidor y Android. El primer inicio puede tardar varios minutos."
        self.stop = asyncio.Event()
        self.stream_failed = asyncio.Event()
        self.emulator = None
        self.frame = None
        self.notice = None
        self.size = (0, 0)
        self.viewers = set()
        self.operator = None
        self.threads = []
        self.audio_started = False
        self.startup_log = self.args.state / "browser" / "startup.log"
        self.assets = {path: ((TOOLS / name).read_bytes(), mime) for path, (name, mime) in ASSETS.items()}

    def status(self, stage, message):
        self.stage, self.message = stage, message

    def reply(self, status, body=b"", content_type="text/plain; charset=utf-8"):
        headers = Headers([
            ("Content-Type", content_type),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Cross-Origin-Resource-Policy", "same-origin"),
            ("Content-Security-Policy", f"default-src 'self'; connect-src 'self' ws://{self.host}; "
                                        "img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'"),
            ("Connection", "close"),
        ])
        return Response(status, status.phrase, headers, body)

    def request(self, _connection, request):
        if request.headers.get_all("Host") != [self.host]:
            return self.reply(HTTPStatus.FORBIDDEN)
        if request.path == "/play":
            if request.headers.get_all("Origin") != [f"http://{self.host}"]:
                return self.reply(HTTPStatus.FORBIDDEN)
            return None
        if request.path == "/status":
            body = json.dumps({"stage": self.stage, "message": self.message}).encode("utf-8")
            return self.reply(HTTPStatus.OK, body, "application/json")
        if request.path == "/favicon.ico":
            return self.reply(HTTPStatus.NO_CONTENT)
        if request.path in self.assets:
            body, content_type = self.assets[request.path]
            return self.reply(HTTPStatus.OK, body, content_type)
        return self.reply(HTTPStatus.NOT_FOUND)

    def publish_frame(self, width, height, frame):
        if self.stop.is_set() or self.stream_failed.is_set():
            return
        self.frame = frame
        self.size = width, height
        if self.stage == "starting":
            self.status("ready", "Juego conectado.")
        for viewer in self.viewers:
            viewer.update.set()

    def fail_stream(self, error):
        if not self.stop.is_set() and not self.stream_failed.is_set():
            print(f"Se interrumpió la sesión de Android. {error}", flush=True)
            self.stream_failed.set()

    def stream_frames(self, emulator):
        last_frame = 0.0
        try:
            for width, height, pixels in emulator.frames():
                now = time.monotonic()
                if now - last_frame < 1 / 32:
                    continue
                last_frame = now
                buffer = BytesIO()
                Image.frombytes("RGB", (width, height), pixels).save(buffer, "JPEG", quality=86)
                self.loop.call_soon_threadsafe(self.publish_frame, width, height, b"V" + buffer.getvalue())
        except Exception as error:
            self.loop.call_soon_threadsafe(self.fail_stream, error)
        else:
            self.loop.call_soon_threadsafe(self.fail_stream, "El emulador cerró el vídeo.")

    def stream_audio(self, emulator):
        try:
            for pcm in emulator.audio():
                self.loop.call_soon_threadsafe(self.publish_audio, b"A" + pcm)
        except Exception as error:
            self.loop.call_soon_threadsafe(self.report_audio_error, error)

    def report_audio_error(self, error):
        if self.emulator is not None and not self.stop.is_set():
            print(f"El sonido dejó de estar disponible. {error}", flush=True)
            self.audio_started = False

    def publish_audio(self, pcm):
        for viewer in self.viewers:
            if viewer.sound:
                viewer.audio.append(pcm)
                viewer.update.set()

    def start_stream(self, target):
        self.threads[:] = [thread for thread in self.threads if thread.is_alive()]
        thread = threading.Thread(target=target, args=(self.emulator,), daemon=True)
        self.threads.append(thread)
        thread.start()

    async def write_frames(self, connection, viewer):
        while True:
            await viewer.update.wait()
            viewer.update.clear()
            if viewer.document is not None:
                packet, viewer.document = viewer.document, None
                await connection.send(packet)
            if self.notice is not None and viewer.last_notice is not self.notice:
                viewer.last_notice = self.notice
                await connection.send(self.notice)
            if self.frame is not None and viewer.last_frame is not self.frame:
                viewer.last_frame = self.frame
                await connection.send(self.frame)
            while viewer.audio:
                await connection.send(viewer.audio.popleft())

    async def touch(self, viewer, message):
        phase = message.get("phase")
        x, y = message.get("x"), message.get("y")
        if (phase not in ("down", "move", "up") or type(x) not in (int, float)
                or type(y) not in (int, float) or not (0 <= x <= 1 and 0 <= y <= 1)):
            return
        if message.get("type") == "pinch":
            radius = message.get("radius")
            if type(radius) not in (int, float) or not (0 < radius <= min(x, 1 - x)):
                return
            positions = {0: x - radius, 1: x + radius}
        else:
            point_id = message.get("id")
            if type(point_id) is not int or not 0 <= point_id < 10:
                return
            positions = {point_id: x}
        if phase == "down":
            if self.operator not in (None, viewer) or positions.keys() & viewer.contacts.keys():
                return
            self.operator = viewer
        elif not positions.keys() <= viewer.contacts.keys():
            return
        width, height = self.size
        points = [{"id": i, "x": round(px * (width - 1)), "y": round(y * (height - 1)),
                   "pressure": 0 if phase == "up" else 512} for i, px in positions.items()]
        viewer.contacts.update({p["id"]: p for p in points})
        await asyncio.to_thread(self.emulator.touch, points)
        if phase == "up":
            for i in positions:
                viewer.contacts.pop(i, None)
            if not viewer.contacts and self.operator is viewer:
                self.operator = None

    async def receive(self, viewer, raw):
        if not isinstance(raw, str):
            return
        try:
            message = json.loads(raw)
        except (ValueError, RecursionError):
            return
        if not isinstance(message, dict):
            return
        action = message.get("type")
        if action == "stop":
            self.status("stopping", "Guardando la partida y deteniendo el servidor…")
            self.stop.set()
        elif action == "audio" and type(message.get("enabled")) is bool:
            viewer.sound = message["enabled"]
            if not viewer.sound:
                viewer.audio.clear()
            elif self.emulator and not self.audio_started:
                self.audio_started = True
                self.start_stream(self.stream_audio)
        elif self.emulator and self.stage == "ready":
            if action in ("touch", "pinch"):
                await self.touch(viewer, message)
            elif action == "key":
                key = message.get("key")
                if isinstance(key, str) and (key in KEYS or (len(key) == 1 and " " <= key <= "~")):
                    await asyncio.to_thread(self.emulator.key, key)

    async def play(self, connection):
        if len(self.viewers) >= MAX_VIEWERS:
            await connection.close(1013, "Cierra otra pestaña del juego y vuelve a conectar.")
            return
        viewer = Viewer()
        self.viewers.add(viewer)
        viewer.update.set()
        writer = asyncio.create_task(self.write_frames(connection, viewer))
        try:
            async for raw in connection:
                try:
                    await self.receive(viewer, raw)
                except Exception as error:
                    self.fail_stream(error)
                    break
        except ConnectionClosed:
            pass
        finally:
            writer.cancel()
            with suppress(asyncio.CancelledError, ConnectionClosed):
                await writer
            if self.operator is viewer:
                try:
                    if self.emulator and viewer.contacts:
                        release = [dict(point, pressure=0) for point in viewer.contacts.values()]
                        await asyncio.to_thread(self.emulator.touch, release)
                except Exception as error:
                    self.fail_stream(error)
                finally:
                    self.operator = None
            self.viewers.remove(viewer)

    def command(self, port, ready, stop):
        powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        command = [
            str(powershell), "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
            str(TOOLS.parent / "Start-Local.ps1"), "-StateRoot", str(self.args.state),
            "-EmulatorPort", str(self.args.emulator_port), "-Headless", "-BrowserControlPort", str(port),
            "-BrowserOwnerPid", str(os.getpid()), "-ReadyFile", str(ready), "-StopFile", str(stop), "-OutputUtf8",
        ]
        if self.args.sdk is not None:
            command += ["-SdkRoot", str(self.args.sdk)]
        settings = read_settings(self.args.state)
        if isinstance(settings.get("ResourceBaseUrl"), str) and settings["ResourceBaseUrl"]:
            command += ["-ResourceBaseUrl", settings["ResourceBaseUrl"]]
        if self.args.language == "en" or (self.args.language == "auto" and settings.get("EnglishMode", True)):
            command.append("-English")
        if settings.get("AnimateHomeCharacter", True):
            command.append("-AnimateHomeCharacter")
        if settings.get("SeasonalEvents") is False:
            command += ["-SeasonalEvents", "none"]
        if settings.get("IncludeTrainingEvents") is True:
            command.append("-IncludeTrainingEvents")
        if settings.get("LocalPhotoPractice") is True:
            command.append("-LocalPhotoPractice")
        return command

    async def run_android(self):
        self.startup_log.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="browser-", dir=self.args.state / "temp") as control:
            ready = Path(control) / "ready.json"
            stop = Path(control) / "stop"
            with local_listener(0, (self.args.emulator_port, self.args.emulator_port + 1, 18443)) as reservation:
                port = reservation.getsockname()[1]
            try:
                with self.startup_log.open("wb") as log:
                    process = subprocess.Popen(self.command(port, ready, stop), cwd=TOOLS.parent, stdin=subprocess.DEVNULL,
                                               stdout=log, stderr=subprocess.STDOUT,
                                               creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError as error:
                self.status("error", f"No se pudo iniciar el servidor local. {error}")
                return
            try:
                while not (self.stop.is_set() or ready.is_file()):
                    if process.poll() is not None:
                        raise RuntimeError(f"El juego se cerró durante el arranque (código {process.returncode}).")
                    await asyncio.sleep(0.25)
                if self.stop.is_set():
                    return
                data = json.loads(ready.read_text(encoding="utf-8"))
                self.emulator = await asyncio.to_thread(connect_emulator, data, port, self.args.emulator_port)
                self.start_stream(self.stream_frames)
                if any(viewer.sound for viewer in self.viewers):
                    self.audio_started = True
                    self.start_stream(self.stream_audio)
                while not (self.stop.is_set() or self.stream_failed.is_set()):
                    if process.poll() is not None:
                        raise RuntimeError(f"El juego se cerró (código {process.returncode}).")
                    await asyncio.sleep(0.25)
                if self.stream_failed.is_set():
                    raise RuntimeError("Se interrumpió la conexión con Android.")
            except Exception as error:
                print(error, flush=True)
                self.status("error", f"{error} Consulta {self.startup_log}.")
            finally:
                stop.touch()
                if self.emulator:
                    self.emulator.close()
                    self.emulator = None
                for thread in self.threads:
                    await asyncio.to_thread(thread.join, 2)
                code = await asyncio.to_thread(process.wait)
                if self.stop.is_set() and code:
                    print(f"Android devolvió el código {code}. Consulta {self.startup_log}.", flush=True)


async def run(args):
    excluded = (args.emulator_port, args.emulator_port + 1)
    try:
        listener = local_listener(args.port, excluded)
    except OSError:
        listener = local_listener(0, excluded)
    with listener:
        port = listener.getsockname()[1]
        game = LocalGame(args, port)
        url = f"http://{game.host}"
        async with serve(game.play, sock=listener, process_request=game.request, origins=[url], max_size=2048,
                         compression=None, close_timeout=2, server_header=None):
            print(f"To Love Ru en el navegador  {url}", flush=True)
            print("Para cerrar, pulsa Detener en la pestaña o Ctrl+C en esta ventana.", flush=True)
            if not args.no_open:
                try:
                    os.startfile(url)
                except OSError:
                    print("Abre la dirección de arriba en tu navegador.", flush=True)
            android = asyncio.create_task(game.run_android())
            stop = asyncio.create_task(game.stop.wait())
            try:
                await asyncio.wait((android, stop), return_when=asyncio.FIRST_COMPLETED)
                if android.done():
                    android.result()
                    await game.stop.wait()
            finally:
                game.stop.set()
                stop.cancel()
                await android


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--sdk", type=Path)
    parser.add_argument("--language", choices=("auto", "en", "ja"), default="auto")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--emulator-port", type=int, default=5562)
    parser.add_argument("--no-open", action="store_true")
    try:
        asyncio.run(run(parser.parse_args()))
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
