"""Send one launcher request over the existing authenticated game TLS route."""

import argparse
from base64 import b64encode
from hashlib import sha256
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import socket
import ssl
import sys

from game_transport import CLUB_LIMIT, CLUB_RPC, GAME_HOSTS, LAUNCHER_SOCIAL, MAX_REQUEST_BYTES
from remote_client import public_transport, private_context


_RESPONSE_LIMIT = 2 * 1024 * 1024


def exchange(stream: socket.socket, context: ssl.SSLContext, body: bytes) -> dict:
    with closing(HTTPConnection(GAME_HOSTS[0], timeout=5)) as connection:
        connection.sock = context.wrap_socket(stream, server_hostname=GAME_HOSTS[0])
        connection.request("POST", CLUB_RPC if len(body) > MAX_REQUEST_BYTES else LAUNCHER_SOCIAL, body, {"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                return {"error": "This server does not support launcher social features."}
            data = response.read(_RESPONSE_LIMIT + 1)
            if len(data) > _RESPONSE_LIMIT:
                raise ValueError("Invalid response size")
            result = json.loads(data)
            if not isinstance(result, dict):
                raise ValueError("Invalid response")
            return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url")
    group.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--ca", type=Path)
    parser.add_argument("--ca-fingerprint", help="Base64 SHA-256 of the certificate DER used to select the launcher account")
    args = parser.parse_args()
    try:
        body = sys.stdin.buffer.read(CLUB_LIMIT + 1)
        if not body or len(body) > CLUB_LIMIT:
            raise ValueError("Invalid request size")
        if args.url:
            _, probe_stream, tls, _, _ = public_transport(args.url)
            with probe_stream() as stream:
                result = exchange(stream, tls, body)
        else:
            if not args.ca or not args.port or not 1 <= args.port <= 65535:
                raise ValueError("Invalid direct endpoint")
            with args.ca.open("rb") as source:
                pem = source.read(16 * 1024 + 1)
            tls = private_context(pem)
            if args.ca_fingerprint:
                der = ssl.PEM_cert_to_DER_cert(pem.decode("ascii").strip())
                if b64encode(sha256(der).digest()).decode("ascii") != args.ca_fingerprint:
                    raise ValueError("The server certificate changed.")
            with socket.create_connection((args.host, args.port), timeout=5) as stream:
                result = exchange(stream, tls, body)
    except (OSError, ValueError, HTTPException, RecursionError):
        result = {"error": "Could not connect. Check the server address and certificate."}
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
