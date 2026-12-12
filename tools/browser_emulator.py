"""Loopback client for the Android Emulator's authenticated gRPC service."""

from collections.abc import Iterable, Iterator
from typing import TypedDict

import grpc
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory


_SERVICE = "/android.emulation.control.EmulatorController/"
_RGB888 = 2
_PCM_RATE = 48000
_STEREO = 1
_SIGNED_16_LE = 1
_KEY_PRESS = 2
_RPC_TIMEOUT = 5


class Contact(TypedDict):
    id: int
    x: int
    y: int
    pressure: int


def _wire_messages():
    # Retain only the fields used from <Android SDK>/emulator/lib/emulator_controller.proto.
    # Protobuf ignores omitted fields. The enum fields use the same varint encoding as uint32.
    schema = descriptor_pb2.FileDescriptorProto(name="browser_emulator.proto", package="gravure.emulator",
                                                syntax="proto3")
    field_type = descriptor_pb2.FieldDescriptorProto

    def message(name, *fields):
        definition = schema.message_type.add(name=name)
        for field_name, number, field_kind in fields:
            field = definition.field.add(name=field_name, number=number, label=field_type.LABEL_OPTIONAL)
            if field_kind == "Touch[]":
                field.label = field_type.LABEL_REPEATED
                field.type = field_type.TYPE_MESSAGE
                field.type_name = ".gravure.emulator.Touch"
            elif field_kind == "ImageFormat":
                field.type = field_type.TYPE_MESSAGE
                field.type_name = ".gravure.emulator.ImageFormat"
            else:
                field.type = getattr(field_type, "TYPE_" + field_kind)

    message("ImageFormat", ("format", 1, "UINT32"), ("width", 3, "UINT32"), ("height", 4, "UINT32"))
    message("Image", ("format", 1, "ImageFormat"), ("width", 2, "UINT32"), ("height", 3, "UINT32"),
            ("image", 4, "BYTES"))
    message("AudioFormat", ("sampling_rate", 1, "UINT64"), ("channels", 2, "UINT32"), ("format", 3, "UINT32"))
    message("AudioPacket", ("audio", 3, "BYTES"))
    message("Touch", ("x", 1, "INT32"), ("y", 2, "INT32"), ("identifier", 3, "INT32"), ("pressure", 4, "INT32"))
    message("TouchEvent", ("touches", 1, "Touch[]"))
    message("KeyboardEvent", ("event_type", 2, "UINT32"), ("key", 4, "STRING"))
    pool = descriptor_pool.DescriptorPool()
    pool.Add(schema)
    return message_factory.GetMessageClassesForFiles([schema.name], pool)


_MESSAGES = _wire_messages()
_ImageFormat = _MESSAGES["gravure.emulator.ImageFormat"]
_Image = _MESSAGES["gravure.emulator.Image"]
_AudioFormat = _MESSAGES["gravure.emulator.AudioFormat"]
_AudioPacket = _MESSAGES["gravure.emulator.AudioPacket"]
_TouchEvent = _MESSAGES["gravure.emulator.TouchEvent"]
_KeyboardEvent = _MESSAGES["gravure.emulator.KeyboardEvent"]


class Emulator:
    def __init__(self, port: int, token: str):
        if not 1 <= port <= 65535:
            raise ValueError("Invalid Android Emulator gRPC port.")
        if not token or any(ord(char) < 33 or ord(char) > 126 for char in token):
            raise ValueError("Invalid Android Emulator gRPC token.")
        self._metadata = (("authorization", f"Bearer {token}"),)
        self._channel = grpc.insecure_channel(
            f"127.0.0.1:{port}",
            options=(("grpc.enable_http_proxy", 0), ("grpc.max_receive_message_length", 16 * 1024 * 1024)),
        )
        self._status = self._channel.unary_unary(_SERVICE + "getStatus")
        self._frames = self._channel.unary_stream(_SERVICE + "streamScreenshot", response_deserializer=_Image.FromString)
        self._audio = self._channel.unary_stream(_SERVICE + "streamAudio", response_deserializer=_AudioPacket.FromString)
        self._touch = self._channel.unary_unary(_SERVICE + "sendTouch")
        self._key = self._channel.unary_unary(_SERVICE + "sendKey")

    def ready(self, timeout: float = _RPC_TIMEOUT) -> None:
        """Check that the authenticated emulator controller accepts calls."""
        self._status(b"", timeout=timeout, metadata=self._metadata, wait_for_ready=True)

    def frames(self, width: int = 0, height: int = 0) -> Iterator[tuple[int, int, bytes]]:
        """Yield display width, height and packed RGB888 pixels in top-to-bottom order."""
        request = _ImageFormat(format=_RGB888, width=width, height=height)
        stream = self._frames(request.SerializeToString(), metadata=self._metadata)
        try:
            for frame in stream:
                frame_width = frame.format.width or frame.width
                frame_height = frame.format.height or frame.height
                if not frame_width or not frame_height:
                    continue
                # Protobuf materializes a fresh Python bytes object on every access.
                pixels = frame.image
                if len(pixels) != frame_width * frame_height * 3:
                    raise ValueError("Android Emulator returned an invalid RGB frame.")
                yield frame_width, frame_height, pixels
        finally:
            stream.cancel()

    def audio(self) -> Iterator[bytes]:
        """Yield interleaved stereo signed 16-bit little-endian PCM at 48 kHz."""
        request = _AudioFormat(sampling_rate=_PCM_RATE, channels=_STEREO, format=_SIGNED_16_LE)
        stream = self._audio(request.SerializeToString(), metadata=self._metadata)
        try:
            for packet in stream:
                if packet.audio:
                    if len(packet.audio) % 4:
                        raise ValueError("Android Emulator returned an incomplete stereo sample.")
                    yield packet.audio
        finally:
            stream.cancel()

    def touch(self, points: Iterable[Contact]) -> None:
        event = _TouchEvent()
        for point in points:
            event.touches.add(identifier=point["id"], x=point["x"], y=point["y"], pressure=point["pressure"])
        self._touch(event.SerializeToString(), timeout=_RPC_TIMEOUT, metadata=self._metadata)

    def key(self, key: str) -> None:
        event = _KeyboardEvent(event_type=_KEY_PRESS, key=key)
        self._key(event.SerializeToString(), timeout=_RPC_TIMEOUT, metadata=self._metadata)

    def close(self) -> None:
        """Cancel active streams and release the emulator connection."""
        self._channel.close()
