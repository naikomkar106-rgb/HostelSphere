"""Render simulated receipts with embedded Unicode fonts and HarfBuzz glyph positions."""

import asyncio
from functools import lru_cache
import json
import os
from pathlib import Path
from shutil import which
from struct import unpack_from
from textwrap import wrap
from threading import BoundedSemaphore
import zlib

ASSETS = Path(__file__).with_name("receipt_assets")
FONT_NAMES = {
    "Latin": "NotoSans-Regular",
    "Devanagari": "NotoSansDevanagari-Regular",
    "Kannada": "NotoSansKannada-Regular",
}
RENDER_SLOTS = BoundedSemaphore(2)
SHAPE_TIMEOUT = 8


class ReceiptRenderError(Exception):
    """Receipt rendering failed independently of any ledger outcome."""


async def _shape(lines):
    node = which("node")
    if node is None:
        raise ReceiptRenderError("Node is unavailable.")
    # Send receipt fields on stdin and scope the child's environment to OS startup.
    environment = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
    process = await asyncio.create_subprocess_exec(
        node, str(ASSETS / "shape.cjs"), stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, env=environment,
    )
    try:
        output, _ = await asyncio.wait_for(process.communicate(json.dumps(lines).encode("utf-8")), SHAPE_TIMEOUT)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise
    if process.returncode:
        raise ReceiptRenderError("A receipt could not be shaped with the bundled fonts.")
    return json.loads(output)


@lru_cache(maxsize=len(FONT_NAMES))
def _font_data(script):
    name = FONT_NAMES[script]
    raw = (ASSETS / (name + ".ttf")).read_bytes()
    count = unpack_from(">H", raw, 4)[0]
    offsets = {}
    for index in range(count):
        tag, _, offset, _ = unpack_from(">4sIII", raw, 12 + 16 * index)
        offsets[tag] = offset
    head, hhea = offsets[b"head"], offsets[b"hhea"]
    units = unpack_from(">H", raw, head + 18)[0]
    box = unpack_from(">hhhh", raw, head + 36)
    ascent, descent = unpack_from(">hh", raw, hhea + 4)
    metrics = tuple(round(number * 1000 / units) for number in (*box, ascent, descent))
    return name, units, metrics, len(raw), zlib.compress(raw)


def _stream(payload, attributes=b""):
    return b"<< /Length " + str(len(payload)).encode("ascii") + b" " + attributes + b" >>\nstream\n" + payload + b"\nendstream"


def _embed_font(objects, script):
    name, _, metrics, length, compressed = _font_data(script)
    reference = len(objects) + 1
    left, bottom, right, top, ascent, descent = metrics
    entries = (
        f"<< /Type /Font /Subtype /Type0 /BaseFont /{name} /Encoding /Identity-H "
        f"/DescendantFonts [{reference + 1} 0 R] >>",
        f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{name} /CIDToGIDMap /Identity "
        f"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
        f"/FontDescriptor {reference + 2} 0 R /DW 1000 >>",
        f"<< /Type /FontDescriptor /FontName /{name} /Flags 4 /FontBBox [{left} {bottom} {right} {top}] "
        f"/Ascent {ascent} /Descent {descent} /CapHeight {ascent} /ItalicAngle 0 /StemV 80 "
        f"/FontFile2 {reference + 3} 0 R >>",
    )
    objects.extend(entry.encode("ascii") for entry in entries)
    objects.append(_stream(compressed, f"/Filter /FlateDecode /Length1 {length}".encode("ascii")))
    return reference


def _write_pdf(objects):
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(pdf)


def render_receipt(lines):
    wrapped = [part for line in lines for part in (wrap(line, width=78, break_long_words=False) or [""])]
    if len(wrapped) > 40 or any(len(part) > 512 for part in wrapped):
        raise ReceiptRenderError("Receipt text exceeds the supported page size.")
    if not RENDER_SLOTS.acquire(timeout=SHAPE_TIMEOUT):
        raise ReceiptRenderError("Receipt rendering is busy.")
    try:
        shaped = asyncio.run(_shape(wrapped))
    except (OSError, TimeoutError, ValueError):
        raise ReceiptRenderError("Receipt shaping is unavailable.") from None
    finally:
        RENDER_SLOTS.release()

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"",
        b"",
    ]
    used = {script for line in shaped for script, _ in line}
    fonts = {script: _embed_font(objects, script) for script in FONT_NAMES if script in used}
    resources = " ".join(f"/{script} {ref} 0 R" for script, ref in fonts.items())
    objects[2] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                  f"/Resources << /Font << {resources} >> >> /Contents 4 0 R >>").encode("ascii")
    commands = []
    for index, (text, runs) in enumerate(zip(wrapped, shaped, strict=True)):
        if not runs:
            continue
        width = sum(sum(glyph[1] for glyph in glyphs) / _font_data(script)[1] for script, glyphs in runs)
        font_size = min(12, 495 / width) if width > 0 else 12
        actual_text = (b"\xfe\xff" + text.encode("utf-16-be")).hex()
        commands.append(f"/Span << /ActualText <{actual_text}> >> BDC BT")
        x, y = 50.0, 785 - index * 18
        for script, glyphs in runs:
            commands.append(f"/{script} {font_size:.4f} Tf")
            scale = font_size / _font_data(script)[1]
            for glyph, advance, dx, dy in glyphs:
                commands.append(f"1 0 0 1 {x + dx * scale:.4f} {y + dy * scale:.4f} Tm <{glyph:04x}> Tj")
                x += advance * scale
        commands.append("ET EMC")
    objects[3] = _stream("\n".join(commands).encode("ascii"))
    return _write_pdf(objects)
