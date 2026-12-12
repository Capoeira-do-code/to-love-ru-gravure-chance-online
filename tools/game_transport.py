"""Wire protocol shared by the Windows client and the game service."""

import argparse
import json
import select
import socket
import ssl
from http.client import HTTPException, HTTPSConnection
from pathlib import Path


GAME_HOSTS = (
    "toloveru-darkness-sg.com",
    "application.toloveru-darkness-sg.com",
)
MAX_REQUEST_BYTES = 64 * 1024
CLUB_LIMIT = 480 * 1024
CLUB_RPC = "/local/workshop/club"
GUEST_SLOT_STATUS = "/local/workshop/guest-slot"
SERVICE_HEALTH = "/local/workshop/health"
LAUNCHER_SOCIAL = "/local/workshop/social"
LAUNCHER_GAME = "/local/workshop/game"
TUNNEL_ACCEPTED = b"HTTP/1.1 200 Connection Established\r\n\r\n"
SERVICE_PROTOCOL = "gravure-workshop/1"


def check_guest_slot(port: int, certificate_dir: Path, guest_slot: str) -> None:
    context = ssl.create_default_context(cafile=str(certificate_dir / "ca.pem"))
    # The private CA is trusted here. The TLS service has domain names from the APK,
    # while this host-side check always connects to the local IPv4 listener.
    context.check_hostname = False
    connection = HTTPSConnection("127.0.0.1", port, timeout=5, context=context)
    try:
        connection.request("GET", GUEST_SLOT_STATUS)
        response = connection.getresponse()
        if response.status != 200 or json.loads(response.read(4096)) != {"guestSlot": guest_slot}:
            raise ValueError("The local server belongs to a different guest slot.")
    finally:
        connection.close()


def copy_game_stream(plain: socket.socket, secure: ssl.SSLSocket) -> None:
    """Pump an opaque native game TLS session inside its launcher transport."""
    peers = {plain: secure, secure: plain}
    for stream in peers:
        stream.settimeout(5)
    while True:
        readable = [secure] if secure.pending() else select.select(list(peers), [], [], 12)[0]
        if not readable:
            return
        for source in readable:
            data = source.recv(65536)
            if not data:
                return
            peers[source].sendall(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check the selected local guest slot.")
    parser.add_argument("--certificate-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--guest-slot", required=True)
    args = parser.parse_args()
    try:
        check_guest_slot(args.port, args.certificate_dir, args.guest_slot)
    except (HTTPException, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
