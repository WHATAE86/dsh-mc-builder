"""Minimal big-endian NBT reader/writer (only what .litematic needs)."""
from __future__ import annotations

import struct
import numpy as np

TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


# --------------------------------------------------------------------------- write
def utf(s: str) -> bytes:
    b = s.encode("utf-8")
    if len(b) > 0xFFFF:
        raise ValueError("NBT string too long")
    return struct.pack(">H", len(b)) + b


def tag_named(tag_type: int, name: str, payload: bytes) -> bytes:
    return bytes([tag_type]) + utf(name) + payload


def tag_int(name: str, value) -> bytes:
    return tag_named(TAG_INT, name, struct.pack(">i", int(value)))


def tag_long(name: str, value) -> bytes:
    return tag_named(TAG_LONG, name, struct.pack(">q", int(value)))


def tag_string(name: str, value: str) -> bytes:
    return tag_named(TAG_STRING, name, utf(str(value)))


def tag_compound(name: str, fields) -> bytes:
    """`fields` is an iterable of already-encoded named tags."""
    return tag_named(TAG_COMPOUND, name, b"".join(fields) + b"\x00")


def tag_list(name: str, elem_type: int, items) -> bytes:
    items = list(items)
    return tag_named(
        TAG_LIST, name, bytes([elem_type]) + struct.pack(">i", len(items)) + b"".join(items)
    )


def tag_long_array_header(name: str, count: int) -> bytes:
    """Named TAG_Long_Array header WITHOUT payload; stream `count` big-endian int64 after it."""
    return tag_named(TAG_LONG_ARRAY, name, struct.pack(">i", int(count)))


# --------------------------------------------------------------------------- read
class NBTReader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.size = len(data)

    def _u8(self) -> int:
        if self.pos >= self.size:
            raise ValueError("unexpected end of NBT data")
        v = self.data[self.pos]
        self.pos += 1
        return v

    def _get(self, fmt: str):
        n = struct.calcsize(fmt)
        if self.pos + n > self.size:
            raise ValueError("unexpected end of NBT data")
        v = struct.unpack_from(fmt, self.data, self.pos)[0]
        self.pos += n
        return v

    def _nstr(self) -> str:
        n = self._get(">H")
        if self.pos + n > self.size:
            raise ValueError("unexpected end of NBT string")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return bytes(b).decode("utf-8", errors="replace")

    def payload(self, t: int):
        if t == TAG_END:
            return None
        if t == TAG_BYTE:
            return self._get(">b")
        if t == TAG_SHORT:
            return self._get(">h")
        if t == TAG_INT:
            return self._get(">i")
        if t == TAG_LONG:
            return self._get(">q")
        if t == TAG_FLOAT:
            return self._get(">f")
        if t == TAG_DOUBLE:
            return self._get(">d")
        if t == TAG_BYTE_ARRAY:
            n = self._get(">i")
            if n < 0 or self.pos + n > self.size:
                raise ValueError("bad byte array length")
            b = bytes(self.data[self.pos:self.pos + n])
            self.pos += n
            return b
        if t == TAG_STRING:
            return self._nstr()
        if t == TAG_LIST:
            et = self._u8()
            n = self._get(">i")
            if n < 0:
                raise ValueError("bad list length")
            if et == TAG_END and n > 0:
                raise ValueError("non-empty list of TAG_End")
            return [self.payload(et) for _ in range(n)]
        if t == TAG_COMPOUND:
            d = {}
            while True:
                tt = self._u8()
                if tt == TAG_END:
                    break
                name = self._nstr()
                d[name] = self.payload(tt)
            return d
        if t == TAG_INT_ARRAY:
            n = self._get(">i")
            if n < 0 or self.pos + 4 * n > self.size:
                raise ValueError("bad int array length")
            a = np.frombuffer(self.data, dtype=">i4", count=n, offset=self.pos)
            self.pos += 4 * n
            return a
        if t == TAG_LONG_ARRAY:
            n = self._get(">i")
            if n < 0 or self.pos + 8 * n > self.size:
                raise ValueError("bad long array length")
            a = np.frombuffer(self.data, dtype=">i8", count=n, offset=self.pos)
            self.pos += 8 * n
            return a
        raise ValueError(f"unknown NBT tag type {t} at offset {self.pos}")

    def read_root(self):
        t = self._u8()
        if t != TAG_COMPOUND:
            raise ValueError(f"root tag must be TAG_Compound, got {t}")
        name = self._nstr()
        value = self.payload(TAG_COMPOUND)
        return name, value
