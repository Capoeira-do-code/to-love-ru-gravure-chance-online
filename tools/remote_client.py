"""Validate a private Workshop server and relay native game TLS over ADB."""

from __future__ import annotations

import argparse
import json
import os
import re
import select
import socket
import ssl
import sys
from collections.abc import Callable
from contextlib import ExitStack, closing, contextmanager
from functools import partial
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from socketserver import BaseRequestHandler, TCPServer, ThreadingMixIn
from threading import BoundedSemaphore, Event, Lock, Thread, Timer
from time import monotonic, perf_counter
from urllib.parse import urlsplit

from game_transport import (
    GAME_HOSTS, LAUNCHER_GAME, LAUNCHER_VERSION_HEADER, SERVICE_HEALTH, SERVICE_PROTOCOL, TUNNEL_ACCEPTED,
    channel_version, copy_game_stream, update_message, version_key,
)


BOOTSTRAP_ROUTE = "/api/MemberCheckState"
BOOTSTRAP_FIXTURE = Path(__file__).with_name("fixtures") / "boot-response-1.11.2.bin"
RELAY_FIRST_RESPONSE_TIMEOUT = 8
RELAY_PROBE_TIMEOUT = 3
RELAY_PROBE_INTERVAL = 3
VERSION_ENV = "GRAVURE_LAUNCHER_VERSION"


def installed_launcher_version() -> str:
    # Release archives embed the channel in the EXE. The source checkout can
    # also run the transport directly, without a desktop launcher.
    version = os.environ.get(VERSION_ENV)
    if version is None:
        try:
            return channel_version()
        except FileNotFoundError:
            raise ValueError("Open the updated launcher to play online.") from None
    version_key(version)
    return version


class LauncherUpdateRequired(ValueError):
    def __init__(self, installed: str, minimum: str):
        super().__init__(update_message(installed, minimum))
        self.minimum = minimum


class RemoteCheckFailure(ValueError):
    def __init__(self, stage: str, cause: Exception):
        super().__init__(str(cause))
        self.stage = stage


@contextmanager
def _check_stage(stage: str, enabled: bool):
    if not enabled:
        yield
        return
    try:
        yield
    except (LauncherUpdateRequired, RemoteCheckFailure):
        raise
    except (OSError, ValueError, HTTPException) as cause:
        raise RemoteCheckFailure(stage, cause) from cause


def trusted_context(ca_file: Path) -> ssl.SSLContext:
    with ca_file.open("rb") as certificate_file:
        return private_context(certificate_file.read(16 * 1024 + 1))


def private_context(pem: bytes) -> ssl.SSLContext:
    if len(pem) > 16 * 1024 or not re.fullmatch(
        rb"\s*-----BEGIN CERTIFICATE-----\s+[A-Za-z0-9+/=\s]+-----END CERTIFICATE-----\s*", pem
    ):
        raise ValueError("Select a single server CA PEM certificate.")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=pem.decode("ascii"))
    if context.cert_store_stats()["x509_ca"] != 1:
        raise ValueError("Select the server's ca.pem certificate.")
    return context


def check_server(host: str, port: int, ca_file: Path, locale: str) -> tuple[str, int]:
    endpoint, _ = check_direct_server(host, port, ca_file, locale)
    return endpoint


def check_direct_server(
    host: str, port: int, ca_file: Path, locale: str | None, *, verify_bootstrap: bool = False,
    availability: RelayAvailability | None = None, launcher_version: str | None = None,
) -> tuple[tuple[str, int], str]:
    with _check_stage("game-certificate", verify_bootstrap):
        context = trusted_context(ca_file)
    with _check_stage("direct-connection", verify_bootstrap):
        with socket.create_connection((host, port), timeout=5) as remote:
            endpoint = remote.getpeername()[:2]
            verified_locale = check_game_stream(remote, context, locale, diagnose=verify_bootstrap,
                                                launcher_version=launcher_version)
    if verify_bootstrap:
        with _check_stage("bootstrap", True):
            with socket.create_connection(endpoint, timeout=5) as remote:
                check_bootstrap_stream(remote, context, GAME_HOSTS[0], BOOTSTRAP_FIXTURE.read_bytes())
    if availability is not None:
        def verify_health() -> None:
            with socket.create_connection(endpoint, timeout=RELAY_PROBE_TIMEOUT) as remote:
                check_game_stream(remote, context, verified_locale, probe_timeout=RELAY_PROBE_TIMEOUT,
                                  launcher_version=launcher_version)

        availability.check_health = verify_health
    return endpoint, verified_locale


def interrupt_probe(stream: socket.socket) -> None:
    try:
        socket.socket.shutdown(stream, socket.SHUT_RDWR)
    except OSError:
        pass


def check_game_stream(
    remote: socket.socket, context: ssl.SSLContext, locale: str | None, *, diagnose: bool = False,
    probe_timeout: float | None = None, launcher_version: str | None = None,
) -> str:
    game_hostname = GAME_HOSTS[0]
    with closing(HTTPConnection(game_hostname, timeout=5)) as connection, ExitStack() as cleanup:
        try:
            connection.sock = context.wrap_socket(remote, server_hostname=game_hostname,
                                                  do_handshake_on_connect=probe_timeout is None)
            if probe_timeout is not None:
                # Socket idle timeouts alone do not stop a trickling HTTP response.
                deadline = Timer(probe_timeout, interrupt_probe, args=(connection.sock,))
                deadline.daemon = True
                deadline.start()
                cleanup.callback(deadline.cancel)
                connection.sock.do_handshake()
        except ssl.SSLCertVerificationError as cause:
            if not diagnose:
                raise
            raise RemoteCheckFailure("game-certificate", cause) from cause
        with _check_stage("game-certificate", diagnose):
            presented_names = connection.sock.getpeercert().get("subjectAltName", ())
            if any(("DNS", name) not in presented_names for name in GAME_HOSTS):
                raise ValueError("The remote certificate does not cover both game hostnames.")
        with _check_stage("game-health", diagnose):
            connection.request("GET", SERVICE_HEALTH)
            with connection.getresponse() as response:
                if response.status != 200 or response.headers.get_content_type() != "application/json":
                    raise ValueError("The endpoint is not a compatible Workshop server.")
                health = json.loads(response.read(1024))
            if (not isinstance(health, dict) or health.get("protocol") != SERVICE_PROTOCOL
                    or health.get("locale") not in ("en", "ja")):
                raise ValueError("The endpoint is not a compatible Workshop server.")
        # Older servers published only protocol and locale. Check the trusted
        # game endpoint before starting Android or persisting a public CA.
        if launcher_version is not None and "minimumLauncherVersion" in health:
            minimum = health["minimumLauncherVersion"]
            if version_key(launcher_version) < version_key(minimum):
                raise LauncherUpdateRequired(launcher_version, minimum)
        if locale is not None and health["locale"] != locale:
            raise ValueError("Set the launcher language to match the server's catalog (English or Japanese).")
        return health["locale"]


def check_bootstrap_stream(
    stream: socket.socket, context: ssl.SSLContext, game_host: str, expected: bytes,
) -> float:
    """Verify the read-only, unauthenticated response expected by the native client."""
    with closing(HTTPConnection(game_host, timeout=5)) as connection:
        connection.sock = context.wrap_socket(stream, server_hostname=game_host)
        started = perf_counter()
        connection.request("POST", BOOTSTRAP_ROUTE, body=b"")
        with connection.getresponse() as reply:
            if (reply.status != 200 or reply.getheader("X-Error-Code") != "0"
                    or reply.headers.get_content_type() != "application/octet-stream"
                    or reply.read(len(expected) + 1) != expected):
                raise ValueError(f"{game_host} did not return the expected native boot fixture (HTTP {reply.status}).")
        return round((perf_counter() - started) * 1000, 1)


def guest_has_data(stream: socket.socket) -> bool:
    try:
        readable, _, _ = select.select([stream], [], [], 0.1)
        return bool(readable and stream.recv(1, socket.MSG_PEEK))
    except OSError:
        return False


def direct_forward(endpoint: tuple[str, int], client: socket.socket, *,
                   upstream_failed: Callable[[], None] | None = None) -> None:
    try:
        upstream = socket.create_connection(endpoint, timeout=5)
    except OSError:
        if upstream_failed is not None and guest_has_data(client):
            upstream_failed()
        raise
    with upstream:
        client.settimeout(5)
        peers = {client: upstream, upstream: client}
        asked = answered = False
        idle_until = monotonic() + 45
        first_reply_due = None
        while peers:
            wake_at = idle_until if first_reply_due is None else min(idle_until, first_reply_due)
            readable, _, _ = select.select(list(peers), [], [], max(0, wake_at - monotonic()))
            if not readable and monotonic() >= idle_until:
                return
            for source in readable:
                target = peers[source]
                try:
                    chunk = source.recv(65536)
                except OSError:
                    if (upstream_failed is not None and source is upstream and client in peers
                            and (asked or guest_has_data(client))):
                        upstream_failed()
                    raise
                if chunk:
                    if source is upstream:
                        answered = True
                        first_reply_due = None
                    try:
                        target.sendall(chunk)
                    except OSError:
                        if upstream_failed is not None and target is upstream:
                            upstream_failed()
                        raise
                    if source is client:
                        if upstream_failed is not None and not asked and not answered:
                            first_reply_due = monotonic() + RELAY_FIRST_RESPONSE_TIMEOUT
                        asked = True
                else:
                    first_reply_due = None
                    if (upstream_failed is not None and source is upstream and not answered and client in peers
                            and (asked or guest_has_data(client))):
                        upstream_failed()
                    del peers[source]
                    target.shutdown(socket.SHUT_WR)
            if readable:
                idle_until = monotonic() + 45
            if first_reply_due is not None and monotonic() >= first_reply_due:
                first_reply_due = None
                upstream_failed()


def bound_forward(open_stream, context: ssl.SSLContext, binding: str, client: socket.socket, *,
                  availability=None, launcher_version=None):
    """Keep the original TLS stream opaque, including on the public WebSocket route."""
    if launcher_version is None:
        launcher_version = installed_launcher_version()
    version_key(launcher_version)
    request = (f"CONNECT {LAUNCHER_GAME} HTTP/1.1\r\nHost: {GAME_HOSTS[0]}\r\n"
               f"{LAUNCHER_VERSION_HEADER}: {launcher_version}\r\n"
               f"X-Launcher-Binding: {binding}\r\n\r\n").encode("ascii")
    try:
        with open_stream() as remote, context.wrap_socket(remote, server_hostname=GAME_HOSTS[0]) as secure:
            secure.sendall(request)
            with secure.makefile("rb") as reader:
                if reader.read(len(TUNNEL_ACCEPTED)) != TUNNEL_ACCEPTED:
                    raise OSError("The server rejected the dedicated game tunnel.")
            copy_game_stream(client, secure)
    except OSError:
        if availability is not None:
            availability.transport_failed()
        raise


def discover_public_server(url: str, requested_locale: str, ca_output: Path | None) -> Callable[[socket.socket], None]:
    forward, _ = check_public_server(url, requested_locale, ca_output)
    return forward


def _connect_tunnel(url: str, context: ssl.SSLContext, options: dict):
    """Retry early EOF within the same handshake budget, before any game bytes are sent."""
    from websockets.exceptions import InvalidMessage
    from websockets.sync.client import connect

    deadline = monotonic() + options["open_timeout"]
    for attempt in range(3):
        try:
            return connect(url, ssl=context, proxy=None, **options)
        except InvalidMessage as failure:
            # A TLS peer can disappear before sending the HTTP upgrade response.
            # Certificate failures, HTTP rejections and a live tunnel are final.
            remaining = deadline - monotonic()
            if attempt == 2 or not isinstance(failure.__cause__, EOFError) or remaining <= 0:
                raise
            options = {**options, "open_timeout": remaining}


def public_transport(
    url: str, requested_locale: str | None = None, *, verify_bootstrap: bool = False,
    availability: RelayAvailability | None = None,
):
    """Discover the authenticated tunnel shared by game probes, the relay and launcher requests."""
    from websockets.exceptions import WebSocketException
    from workshop_tunnel import DISCOVERY_PATH, TUNNEL_OPTIONS, TUNNEL_PATH, TUNNEL_PROTOCOL, TUNNEL_SUBPROTOCOL, bridge_websocket

    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.path not in ("", "/") or "?" in url or "#" in url):
        raise ValueError("Enter an HTTPS server address with only its hostname and optional port.")
    if parsed.port == 0:
        raise ValueError("The server port must be between 1 and 65535.")
    with _check_stage("public-connection", verify_bootstrap):
        public_tls = ssl.create_default_context()
    with closing(HTTPSConnection(parsed.hostname, parsed.port or 443, timeout=5, context=public_tls)) as connection:
        with _check_stage("public-connection", verify_bootstrap):
            connection.request("GET", DISCOVERY_PATH)
        with _check_stage("discovery", verify_bootstrap):
            with connection.getresponse() as response:
                if response.status != 200 or response.headers.get_content_type() != "application/json":
                    raise ValueError("The endpoint does not publish compatible Workshop connection settings.")
                body = response.read(20 * 1024 + 1)
            if len(body) > 20 * 1024:
                raise ValueError("The server's connection settings are too large.")
            settings = json.loads(body)
            if (not isinstance(settings, dict) or settings.get("protocol") != TUNNEL_PROTOCOL
                    or settings.get("locale") not in ("en", "ja")
                    or not isinstance(settings.get("ca_pem"), str)):
                raise ValueError("The endpoint does not publish compatible Workshop connection settings.")
    locale = settings["locale"]
    if requested_locale is not None and locale != requested_locale:
        raise ValueError("Set the launcher language to match the server's catalog (English or Japanese).")
    with _check_stage("game-certificate", verify_bootstrap):
        pem = settings["ca_pem"].encode("ascii")
        game_tls = private_context(pem)
    tunnel_url = f"wss://{parsed.netloc}{TUNNEL_PATH}"
    client_options = TUNNEL_OPTIONS if verify_bootstrap else {**TUNNEL_OPTIONS, "open_timeout": 10}

    @contextmanager
    def open_tunnel(probe_timeout: float | None = None):
        with _check_stage("tunnel", verify_bootstrap):
            try:
                options = client_options if probe_timeout is None else {**client_options, "open_timeout": probe_timeout}
                with _connect_tunnel(tunnel_url, public_tls, options) as websocket:
                    if websocket.subprotocol != TUNNEL_SUBPROTOCOL:
                        raise ValueError("The server did not negotiate the game tunnel protocol.")
                    yield websocket
            except WebSocketException as error:
                raise OSError(f"Could not connect to the game tunnel: {error}") from error

    def forward(stream: socket.socket) -> None:
        if availability is None:
            with open_tunnel() as websocket:
                bridge_websocket(stream, websocket)
            return
        opened = False
        try:
            with open_tunnel() as websocket:
                opened = True
                observed = ObservedTunnelStream(stream, availability.transport_failed)
                try:
                    bridge_websocket(observed, websocket, on_guest_chunk_sent=observed.guest_chunk_sent)
                finally:
                    observed.finish(websocket.close_code)
        except (OSError, ValueError):
            if not opened and guest_has_data(stream):
                availability.transport_failed()
            raise

    @contextmanager
    def probe_stream(probe_timeout: float | None = None):
        probe, relay = socket.socketpair()
        with probe, relay, open_tunnel(probe_timeout) as websocket:
            worker = Thread(target=bridge_websocket, args=(relay, websocket), daemon=True)
            probe.settimeout(5 if probe_timeout is None else probe_timeout)
            worker.start()
            try:
                yield probe
            finally:
                websocket.close()
                worker.join(timeout=3)

    return forward, probe_stream, game_tls, pem, locale


def check_public_server(
    url: str, requested_locale: str | None, ca_output: Path | None, *, verify_bootstrap: bool = False,
    availability: RelayAvailability | None = None, binding: str | None = None, launcher_version: str | None = None,
) -> tuple[Callable[[socket.socket], None], str]:
    if binding and launcher_version is None:
        launcher_version = installed_launcher_version()
    forward, probe_stream, game_tls, pem, locale = public_transport(
        url, requested_locale, verify_bootstrap=verify_bootstrap, availability=availability,
    )
    with probe_stream() as probe:
        native_locale = check_game_stream(probe, game_tls, None, diagnose=verify_bootstrap,
                                          launcher_version=launcher_version)
    if native_locale != locale:
        with _check_stage("game-health", verify_bootstrap):
            raise ValueError("The game locale does not match the published connection settings.")
    if verify_bootstrap:
        with probe_stream() as probe:
            with _check_stage("bootstrap", True):
                check_bootstrap_stream(probe, game_tls, GAME_HOSTS[0], BOOTSTRAP_FIXTURE.read_bytes())
    if ca_output is not None:
        ca_output.write_bytes(pem)
    if availability is not None:
        def verify_health() -> None:
            with probe_stream(RELAY_PROBE_TIMEOUT) as probe:
                check_game_stream(probe, game_tls, locale, probe_timeout=RELAY_PROBE_TIMEOUT,
                                  launcher_version=launcher_version)

        availability.check_health = verify_health
    if binding:
        forward = partial(bound_forward, probe_stream, game_tls, binding, availability=availability,
                          launcher_version=launcher_version)
    return forward, locale


class ObservedTunnelStream:
    """Observe the first upstream reply and WebSocket closure without changing the stream."""

    def __init__(self, stream: socket.socket, report_failure: Callable[[], None]):
        self.stream = stream
        self.asked = guest_has_data(stream)
        self.answered = self.guest_closed = self.upstream_ended = False
        self._report_failure = report_failure
        self._lock = Lock()
        self._first_reply_timer: Timer | None = None
        self._first_reply_missed = False

    def settimeout(self, seconds: float) -> None:
        self.stream.settimeout(seconds)

    def recv(self, size: int) -> bytes:
        try:
            chunk = self.stream.recv(size)
        except OSError:
            self._close_guest()
            raise
        if not chunk:
            self._close_guest()
            return chunk
        with self._lock:
            self.asked = True
        return chunk

    def guest_chunk_sent(self) -> None:
        with self._lock:
            if self._first_reply_timer is None and not (self.answered or self.guest_closed or self.upstream_ended):
                timer = Timer(RELAY_FIRST_RESPONSE_TIMEOUT, self._first_reply_missing)
                timer.daemon = True
                self._first_reply_timer = timer
                timer.start()

    def sendall(self, data: bytes) -> None:
        if data:
            with self._lock:
                self.answered = True
                self._cancel_first_reply_timer()
        try:
            self.stream.sendall(data)
        except OSError:
            self._close_guest()
            raise

    def shutdown(self, how: int) -> None:
        with self._lock:
            self.upstream_ended = self.asked and not self.guest_closed
            self._cancel_first_reply_timer()
        self.stream.shutdown(how)

    def finish(self, close_code: int | None) -> None:
        with self._lock:
            self._cancel_first_reply_timer()
            never_replied = not self.answered and not self._first_reply_missed
            interrupted = self.answered and close_code != 1000
            if self.upstream_ended and (never_replied or interrupted):
                self._report_failure()

    def _close_guest(self) -> None:
        with self._lock:
            self.guest_closed = True
            self._cancel_first_reply_timer()

    def _cancel_first_reply_timer(self) -> None:
        if self._first_reply_timer is not None:
            self._first_reply_timer.cancel()
            self._first_reply_timer = None

    def _first_reply_missing(self) -> None:
        with self._lock:
            if self._first_reply_timer is not None:
                self._first_reply_missed = True
                self._report_failure()


class RelayAvailability:
    """Publish a presence-only marker after the session's pinned health check fails."""

    def __init__(self, path: Path):
        self.path = path
        self._published = False
        self._requested = Event()
        self._stopped = Event()
        self._lock = Lock()
        self.check_health: Callable[[], None]

    def start(self) -> None:
        Thread(target=self._watch, name="relay-health", daemon=True).start()

    def transport_failed(self) -> None:
        if not self._stopped.is_set():
            self._requested.set()

    def close(self) -> None:
        self._stopped.set()
        self._requested.set()
        self._publish(False)

    def _publish(self, unavailable: bool) -> None:
        with self._lock:
            try:
                if unavailable and not self._published and not self._stopped.is_set():
                    self.path.touch(exist_ok=False)
                    self._published = True
                elif not unavailable and self._published:
                    self.path.unlink(missing_ok=True)
                    self._published = False
            except OSError:
                pass

    def _watch(self) -> None:
        unavailable = False
        while not self._stopped.is_set():
            if not unavailable and not self._published:
                self._requested.wait()
            if self._stopped.is_set():
                return
            self._requested.clear()
            try:
                self.check_health()
            except (OSError, ValueError, HTTPException):
                unavailable = True
            else:
                unavailable = False
            self._publish(unavailable)
            self._stopped.wait(RELAY_PROBE_INTERVAL)


class RelayHandler(BaseRequestHandler):
    def handle(self) -> None:
        self.server.forward(self.request)


class LocalRelay(ThreadingMixIn, TCPServer):
    daemon_threads = True

    def __init__(self, forward: Callable[[socket.socket], None]):
        self.forward = forward
        self.capacity = BoundedSemaphore(16)
        self.timeout = 0.5
        super().__init__(("127.0.0.1", 0), RelayHandler)

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def process_request(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        if not self.capacity.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.capacity.release()
            raise

    def process_request_thread(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.capacity.release()

    def handle_error(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        if not isinstance(sys.exception(), (OSError, ValueError)):
            super().handle_error(request, client_address)


class WindowsProcess:
    """Keep a Windows process handle so PID reuse cannot extend the relay lifetime."""

    def __init__(self, pid: int):
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = wintypes.HANDLE, wintypes.DWORD
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle.restype = wintypes.BOOL
        self.kernel = kernel
        self.handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())

    def running(self) -> bool:
        return self.kernel.WaitForSingleObject(self.handle, 0) == 258  # WAIT_TIMEOUT

    def close(self) -> None:
        self.kernel.CloseHandle(self.handle)


def run_relay(forward: Callable[[socket.socket], None], ready: Path, handoff: Path, parent_pid: int,
              availability: RelayAvailability | None = None) -> None:
    with ExitStack() as cleanup:
        parent = WindowsProcess(parent_pid)
        cleanup.callback(parent.close)
        relay = cleanup.enter_context(LocalRelay(forward))
        cleanup.callback(ready.unlink, missing_ok=True)
        cleanup.callback(handoff.unlink, missing_ok=True)
        if availability is not None:
            cleanup.callback(availability.close)
        publish_status(ready, {"port": relay.server_address[1]})
        while parent.running():
            if handoff.is_file():
                break
            relay.handle_request()
        if not handoff.is_file():
            return
        emulator_pid = int(handoff.read_text(encoding="ascii"))
        if emulator_pid == 0:
            return
        emulator = WindowsProcess(emulator_pid)
        cleanup.callback(emulator.close)
        if availability is not None:
            availability.start()
        ready.unlink(missing_ok=True)
        handoff.unlink()
        while emulator.running():
            relay.handle_request()


def publish_status(path: Path, status: dict) -> None:
    temporary = path.with_suffix(".tmp")
    try:
        temporary.write_text(json.dumps(status), encoding="ascii")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    endpoint = parser.add_mutually_exclusive_group(required=True)
    endpoint.add_argument("--host")
    endpoint.add_argument("--server-url")
    parser.add_argument("--port", type=int)
    parser.add_argument("--ca", type=Path)
    locale_mode = parser.add_mutually_exclusive_group(required=True)
    locale_mode.add_argument("--locale", choices=("en", "ja"))
    locale_mode.add_argument("--discover-locale", action="store_true", help="verify native boot and print the game locale as JSON")
    parser.add_argument("--ready", type=Path)
    parser.add_argument("--handoff", type=Path)
    parser.add_argument("--parent-pid", type=int)
    parser.add_argument("--binding", help="One-launch digest for automatic account linking")
    parser.add_argument("--status-file", type=Path, help="write an empty marker when a running relay cannot reach its server")
    args = parser.parse_args()
    if args.binding is not None and (not args.ready or not re.fullmatch("[0-9a-f]{64}", args.binding)):
        parser.error("--binding requires a 64-digit lowercase hex digest and a running relay")
    if any((args.ready, args.handoff, args.parent_pid)) and not all((args.ready, args.handoff, args.parent_pid)):
        parser.error("relay mode requires --ready, --handoff and --parent-pid")
    if (args.host and (not args.port or not args.ca)) or (args.server_url and args.port is not None):
        parser.error("direct host mode requires --port and --ca, while a server URL includes its port")
    if args.discover_locale and (args.ready or (args.server_url and args.ca)):
        parser.error("locale discovery cannot start a relay or write a CA certificate")
    availability = None
    if args.status_file is not None:
        status = args.status_file
        reserved = (args.ready, args.handoff, args.ca)
        if (not args.ready or not status.is_absolute() or status.suffix != ".relay-unavailable"
                or not status.parent.is_dir() or status.exists() or status.is_symlink()
                or any(path is not None and status.resolve() == path.resolve() for path in reserved)):
            parser.error("relay status requires a new absolute .relay-unavailable file in an existing directory")
        availability = RelayAvailability(status)
    if args.discover_locale:
        # The launcher decodes redirected connection diagnostics as UTF-8.
        sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        # A desktop launch must identify the running EXE. An old binary
        # beside newer scripts cannot inherit the checkout's channel.
        if args.binding and VERSION_ENV not in os.environ:
            raise ValueError("Your launcher did not report its version. Update the launcher to play online.")
        version = installed_launcher_version() if VERSION_ENV in os.environ else None
        if args.server_url:
            forward, locale = check_public_server(args.server_url, args.locale, args.ca,
                                                  verify_bootstrap=args.discover_locale, availability=availability,
                                                  binding=args.binding, launcher_version=version)
        else:
            address, locale = check_direct_server(args.host, args.port, args.ca, args.locale,
                                                  verify_bootstrap=args.discover_locale, availability=availability,
                                                  launcher_version=version)
            forward = partial(direct_forward, address,
                              upstream_failed=availability.transport_failed if availability is not None else None)
            if args.binding:
                forward = partial(bound_forward, partial(socket.create_connection, address, timeout=5),
                                  trusted_context(args.ca), args.binding, availability=availability,
                                  launcher_version=version)
        if args.ready:
            run_relay(forward, args.ready, args.handoff, args.parent_pid, availability)
        elif args.discover_locale:
            print(json.dumps({"locale": locale}))
    except (OSError, ValueError, HTTPException) as error:
        address = args.server_url or f"{args.host}:{args.port}"
        message = f"Remote server {address}: {error}"
        if isinstance(error, LauncherUpdateRequired):
            message = f"GRAVURE_LAUNCHER_UPDATE={error.minimum}\n{error}"
        elif isinstance(error, RemoteCheckFailure):
            message = f"[gravure:{error.stage}] {message}"
        if args.ready:
            publish_status(args.ready, {"error": message})
        parser.exit(1, message + "\n")


if __name__ == "__main__":
    main()
