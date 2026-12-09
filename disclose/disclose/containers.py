"""Find (and write) metadata blocks inside PNG, JPEG and WebP files.

This module only locates bytes. It does not decide what they mean; that is
`signals.py`'s job. Everything here is pure standard library.
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field

PNG_SIG = b"\x89PNG\r\n\x1a\n"
XMP_PNG_KEY = "XML:com.adobe.xmp"
XMP_JPEG_HEADER = b"http://ns.adobe.com/xap/1.0/\x00"
EXIF_HEADER = b"Exif\x00\x00"

# TIFF/EXIF tags that commonly carry the name of the generating software.
EXIF_TAGS = {0x010E: "ImageDescription", 0x010F: "Make", 0x0110: "Model",
             0x0131: "Software", 0x013B: "Artist", 0x8298: "Copyright"}


@dataclass
class Metadata:
    """Raw metadata pulled out of one image file."""
    format: str                                         # png | jpeg | webp | unknown
    xmp: str = ""                                       # all XMP packets, joined
    text: dict[str, str] = field(default_factory=dict)  # text chunks + EXIF strings
    c2pa: bytes = b""                                   # embedded C2PA/JUMBF bytes


def sniff(data: bytes) -> str:
    if data.startswith(PNG_SIG):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "unknown"


def read(data: bytes) -> Metadata:
    """Extract XMP, text fields, EXIF strings and C2PA bytes from an image."""
    meta = Metadata(sniff(data))
    reader = {"png": _read_png, "jpeg": _read_jpeg, "webp": _read_webp}.get(meta.format)
    if reader:
        try:
            reader(data, meta)
        except (struct.error, IndexError):
            pass  # truncated or malformed file: keep whatever we found so far
    return meta


def write_xmp(data: bytes, xmp: str) -> bytes:
    """Return a copy of the image with its XMP packet replaced by `xmp`."""
    fmt = sniff(data)
    if fmt == "png":
        return _png_set_xmp(data, xmp)
    if fmt == "jpeg":
        return _jpeg_set_xmp(data, xmp)
    raise ValueError(f"writing labels into {fmt} files is not supported (PNG and JPEG are)")


# --------------------------------------------------------------------- PNG

def _png_chunks(data: bytes):
    """Yield (type, body, start, end) for each chunk."""
    pos = len(PNG_SIG)
    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 12 + length
        yield ctype, data[pos + 8:pos + 8 + length], pos, end
        if ctype == b"IEND":
            return
        pos = end


def _png_text(ctype: bytes, body: bytes) -> tuple[str, str] | None:
    key, _, rest = body.partition(b"\x00")
    try:
        if ctype == b"tEXt":
            value = rest.decode("latin-1")
        elif ctype == b"zTXt":
            value = zlib.decompress(rest[1:]).decode("latin-1")
        else:  # iTXt: flag, method, language\0, translated keyword\0, text
            flag, rest = rest[0], rest[2:]
            _, _, rest = rest.partition(b"\x00")
            _, _, text = rest.partition(b"\x00")
            value = (zlib.decompress(text) if flag else text).decode("utf-8", "replace")
    except (zlib.error, IndexError):
        return None
    return key.decode("latin-1"), value


def _read_png(data: bytes, meta: Metadata) -> None:
    for ctype, body, _, _ in _png_chunks(data):
        if ctype in (b"tEXt", b"zTXt", b"iTXt"):
            pair = _png_text(ctype, body)
            if pair and pair[0] == XMP_PNG_KEY:
                meta.xmp += pair[1]
            elif pair:
                meta.text[pair[0]] = pair[1]
        elif ctype == b"eXIf":
            meta.text.update(_exif_strings(body))
        elif ctype == b"caBX":
            meta.c2pa += body


def _png_chunk(ctype: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + ctype + body + struct.pack(">I", zlib.crc32(ctype + body))


def _png_set_xmp(data: bytes, xmp: str) -> bytes:
    body = XMP_PNG_KEY.encode() + b"\x00\x00\x00\x00\x00" + xmp.encode("utf-8")
    new_chunk = _png_chunk(b"iTXt", body)
    out, inserted = [data[:len(PNG_SIG)]], False
    for ctype, chunk_body, start, end in _png_chunks(data):
        is_old_xmp = ctype == b"iTXt" and chunk_body.startswith(XMP_PNG_KEY.encode() + b"\x00")
        if is_old_xmp:
            continue
        if ctype == b"IDAT" and not inserted:   # XMP must come before image data
            out.append(new_chunk)
            inserted = True
        out.append(data[start:end])
    if not inserted:
        raise ValueError("PNG has no image data (IDAT) chunk")
    return b"".join(out)


# -------------------------------------------------------------------- JPEG

def _jpeg_segments(data: bytes):
    """Yield (marker, payload, start, end) for each segment before the image data."""
    pos = 2
    while pos + 4 <= len(data) and data[pos] == 0xFF:
        marker = data[pos + 1]
        if marker == 0xFF:                       # padding byte
            pos += 1
            continue
        if marker in (0xDA, 0xD9):               # start of scan / end of image
            return
        (length,) = struct.unpack(">H", data[pos + 2:pos + 4])
        end = pos + 2 + length
        yield marker, data[pos + 4:end], pos, end
        pos = end


def _read_jpeg(data: bytes, meta: Metadata) -> None:
    for marker, payload, _, _ in _jpeg_segments(data):
        if marker == 0xE1 and payload.startswith(XMP_JPEG_HEADER):
            meta.xmp += payload[len(XMP_JPEG_HEADER):].decode("utf-8", "replace")
        elif marker == 0xE1 and payload.startswith(EXIF_HEADER):
            meta.text.update(_exif_strings(payload[len(EXIF_HEADER):]))
        elif marker == 0xEB and b"c2pa" in payload:   # APP11 JUMBF carrying C2PA
            meta.c2pa += payload
        elif marker == 0xFE:                          # COM segment
            meta.text["Comment"] = payload.decode("utf-8", "replace")


def _jpeg_set_xmp(data: bytes, xmp: str) -> bytes:
    payload = XMP_JPEG_HEADER + xmp.encode("utf-8")
    if len(payload) > 65533:
        raise ValueError("XMP packet too large for a single JPEG segment")
    new_seg = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    out, inserted, last = [data[:2]], False, 2
    for marker, seg_payload, start, end in _jpeg_segments(data):
        if marker == 0xE1 and seg_payload.startswith(XMP_JPEG_HEADER):
            last = end
            continue                             # drop the old XMP packet
        if not inserted and marker not in (0xE0, 0xE1):
            out.append(new_seg)                  # after JFIF/EXIF, before the rest
            inserted = True
        out.append(data[start:end])
        last = end
    if not inserted:
        out.append(new_seg)
    out.append(data[last:])
    return b"".join(out)


# -------------------------------------------------------------------- WebP

def _read_webp(data: bytes, meta: Metadata) -> None:
    pos = 12
    while pos + 8 <= len(data):
        fourcc, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if fourcc == b"XMP ":
            meta.xmp += body.decode("utf-8", "replace")
        elif fourcc == b"EXIF":
            meta.text.update(_exif_strings(body.removeprefix(EXIF_HEADER)))
        elif fourcc == b"C2PA":
            meta.c2pa += body
        pos += 8 + size + (size & 1)             # chunks are padded to even length


# -------------------------------------------------------------------- EXIF

def _exif_strings(tiff: bytes) -> dict[str, str]:
    """Read the ASCII tags we care about from IFD0 of a TIFF/EXIF block."""
    order = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    if not order:
        return {}
    out: dict[str, str] = {}
    try:
        (ifd,) = struct.unpack(order + "I", tiff[4:8])
        (count,) = struct.unpack(order + "H", tiff[ifd:ifd + 2])
        for i in range(count):
            entry = ifd + 2 + 12 * i
            tag, typ, n = struct.unpack(order + "HHI", tiff[entry:entry + 8])
            if tag not in EXIF_TAGS or typ != 2:  # 2 = ASCII
                continue
            if n <= 4:
                raw = tiff[entry + 8:entry + 8 + n]
            else:
                (offset,) = struct.unpack(order + "I", tiff[entry + 8:entry + 12])
                raw = tiff[offset:offset + n]
            out[EXIF_TAGS[tag]] = raw.rstrip(b"\x00").decode("utf-8", "replace")
    except struct.error:
        pass
    return out
