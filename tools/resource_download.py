"""Read verified resource downloads without blocking the stop-file check."""

import time
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread


STOP_POLL_INTERVAL = 0.1


class TransferCancelled(Exception):
    """The launcher requested a stop during resource preparation."""


def check_stop(stop_file: Path | None) -> None:
    if stop_file is not None and stop_file.is_file():
        raise TransferCancelled()


def wait_to_retry(delay: float, stop_file: Path | None) -> None:
    if stop_file is None:
        time.sleep(delay)
        return
    deadline = time.monotonic() + delay
    while (remaining := deadline - time.monotonic()) > 0:
        check_stop(stop_file)
        time.sleep(min(STOP_POLL_INTERVAL, remaining))


class ResourceStream:
    """Wait for headers and each read with separate no-progress deadlines."""

    def __init__(self, opener, request, *, timeout: float, stop_file: Path | None):
        self._opener = opener
        self._request = request
        self._timeout = timeout
        self._stop_file = stop_file
        self._reads: SimpleQueue[int | None] = SimpleQueue()
        self._replies: SimpleQueue[bytes | Exception | None] = SimpleQueue()

    def _serve(self) -> None:
        try:
            with self._opener.open(self._request, timeout=self._timeout) as response:
                read_chunk = response.read1
                self._replies.put(None)
                while (size := self._reads.get()) is not None:
                    self._replies.put(read_chunk(size))
        except Exception as error:
            self._replies.put(error)

    def _receive(self) -> bytes | None:
        deadline = time.monotonic() + self._timeout
        while True:
            check_stop(self._stop_file)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("The resource server stopped responding.")
            interval = remaining if self._stop_file is None else min(STOP_POLL_INTERVAL, remaining)
            try:
                reply = self._replies.get(timeout=interval)
            except Empty:
                continue
            check_stop(self._stop_file)
            if isinstance(reply, Exception):
                raise reply
            return reply

    def __enter__(self):
        check_stop(self._stop_file)
        # A blocked socket can outlive cancellation. The daemon owns only the
        # response, and it performs at most one read requested by the caller.
        Thread(target=self._serve, name="resource-download", daemon=True).start()
        try:
            self._receive()
        except BaseException:
            self._reads.put(None)
            raise
        return self

    def __exit__(self, *_):
        self._reads.put(None)

    def read1(self, size: int) -> bytes:
        self._reads.put(size)
        reply = self._receive()
        assert isinstance(reply, bytes)
        return reply
