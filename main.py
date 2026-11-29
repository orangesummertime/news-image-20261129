#!/usr/bin/env python3
"""Ship the 29 November 2026 front page as this entry's picture.

The newspaper page is stored in this repository as entry.png: a single
1024 by 1024 picture, under one mebibyte, that sums up Sunday
29 November 2026. When this script runs it places that exact picture at
/output/entry.png, or at the folder named by MAKEFUN_OUTPUT_DIR.

Before anything is written the picture is taken apart and put back
together in memory: the header is read, every chunk's stored checksum is
compared with the one computed from its bytes, and the run stops at the
first thing that does not add up. The copy is then hashed and the hash
is compared with the source, so a partial write is caught, not shipped.

The script reads no network and uses no randomness, so running it twice
writes the same bytes twice.
"""

import hashlib
import os
import struct
import sys
import zlib
from pathlib import Path

SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1024 * 1024
EDGE = 1024


class PictureProblem(Exception):
    """Something about entry.png does not hold together."""


class FrontPage:
    """A validated copy of the front-page picture, ready to publish."""

    def __init__(self, path):
        self.path = Path(path)
        self.data = self._read_file()
        self.width, self.height = self._inspect()

    def _read_file(self):
        try:
            data = self.path.read_bytes()
        except OSError as exc:
            raise SystemExit(f"cannot read {self.path}: {exc}")
        if len(data) > MAX_BYTES:
            raise SystemExit(
                f"entry.png is {len(data)} bytes, over the 1 MiB cap")
        if not data.startswith(SIGNATURE):
            raise SystemExit("entry.png does not start with a PNG signature")
        return data

    def _inspect(self):
        """Walk the chunks, checking checksums, and read the dimensions."""
        width = height = None
        cursor = len(SIGNATURE)
        saw_end = False
        while cursor + 8 <= len(self.data):
            (length,) = struct.unpack(">I", self.data[cursor:cursor + 4])
            kind = self.data[cursor + 4:cursor + 8]
            body = self.data[cursor + 8:cursor + 8 + length]
            stored = self.data[cursor + 8 + length:cursor + 12 + length]
            if len(body) != length or len(stored) != 4:
                raise PictureProblem(
                    f"chunk {kind!r} is cut short at the end of the file")
            (want,) = struct.unpack(">I", stored)
            got = zlib.crc32(self.data[cursor + 4:cursor + 8 + length])
            got &= 0xFFFFFFFF
            if got != want:
                raise PictureProblem(
                    f"chunk {kind!r} fails its checksum")
            if kind == b"IHDR":
                if len(body) < 8:
                    raise PictureProblem(
                        "IHDR chunk is cut short before the dimensions")
                width, height = struct.unpack(">II", body[:8])
                if (width, height) != (EDGE, EDGE):
                    raise PictureProblem(
                        f"picture is {width}x{height}, not 1024x1024")
            cursor += 12 + length
            if kind == b"IEND":
                if cursor != len(self.data):
                    raise PictureProblem("bytes follow the IEND chunk")
                saw_end = True
                break
        if width is None:
            raise PictureProblem("no IHDR chunk found")
        if not saw_end:
            raise PictureProblem("no IEND chunk found")
        return width, height

    def publish(self):
        """Write the picture to the output folder and confirm the copy."""
        folder = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "entry.png"
        target.write_bytes(self.data)
        os.chmod(target, 0o644)
        digest = hashlib.sha256(self.data).hexdigest()
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            print(f"error: {target} does not match entry.png",
                  file=sys.stderr)
            raise SystemExit(1)
        print(f"wrote {target} — {self.width}x{self.height}, "
              f"{len(self.data)} bytes, sha256 {digest[:16]}",
              file=sys.stderr)


def main():
    here = Path(__file__).resolve().parent
    try:
        page = FrontPage(here / "entry.png")
    except PictureProblem as problem:
        raise SystemExit(f"entry.png rejected: {problem}")
    page.publish()


if __name__ == "__main__":
    main()
