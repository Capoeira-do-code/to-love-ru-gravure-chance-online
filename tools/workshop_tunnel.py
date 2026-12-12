"""Carry the native TLS byte stream over the Workshop WebSocket protocol."""

import socket
from threading import Thread

from websockets.exceptions import ConnectionClosed


DISCOVERY_PATH = "/.well-known/gravure.json"
TUNNEL_PATH = "/local/workshop/connect"
TUNNEL_SUBPROTOCOL = "gravure-tls-v1"
TUNNEL_PROTOCOL = "gravure-workshop-tunnel/1"
MAX_FRAME = 64 * 1024
TUNNEL_OPTIONS = {
    "subprotocols": [TUNNEL_SUBPROTOCOL],
    "open_timeout": 5,
    "close_timeout": 2,
    "compression": None,
    "max_size": MAX_FRAME,
    "max_queue": 4,
}


def bridge_websocket(stream, websocket, on_guest_chunk_sent=None) -> None:
    def receive_frames() -> None:
        try:
            for frame in websocket:
                if not isinstance(frame, bytes):
                    websocket.close(1003, "Binary TLS frames only")
                    return
                stream.sendall(frame)
        except (ConnectionClosed, OSError):
            pass
        finally:
            try:
                stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    stream.settimeout(45)
    receiver = Thread(target=receive_frames, daemon=True)
    receiver.start()
    try:
        while chunk := stream.recv(MAX_FRAME):
            websocket.send(chunk)
            if on_guest_chunk_sent is not None:
                on_guest_chunk_sent()
    except (ConnectionClosed, OSError):
        pass
    finally:
        websocket.close()
        receiver.join(timeout=3)
