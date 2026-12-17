"""Local, opt-in raster decoding. No path or command supplied by the browser."""
import base64
import io
import os
import asyncio
import re

from functools import lru_cache

from PIL import Image, ImageOps

LIMIT = 3 * 1024 * 1024


async def recognize(encoded):
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    engine = OcrEngine.try_create_from_language(Language("en-US"))
    if not engine:
        raise RuntimeError("No English OCR")
    if encoded is None:
        return "ready"
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(encoded)
    await writer.store_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await engine.recognize_async(bitmap)
    return "\n".join(line.text for line in result.lines)[:12000]


def windows(encoded=None):
    return asyncio.run(asyncio.wait_for(recognize(encoded), 15))


@lru_cache
def status():
    if os.getenv("PMO_OCR") == "windows" and os.name == "nt":
        try:
            if windows() == "ready":
                return "Windows OCR · English"
        except Exception:
            pass
    return "Unavailable"


def inspect(raw, source):
    if not 0 < len(raw) <= LIMIT or not source.strip() or len(source) > 80:
        raise ValueError("Supply a view name and an image up to 3 MiB.")
    try:
        with Image.open(io.BytesIO(raw), formats=("PNG", "JPEG")) as im:
            if (min(im.size) < 32 or max(im.size) > 3000 or im.width * im.height > 5000000
                    or getattr(im, "n_frames", 1) != 1):
                raise ValueError
            clean = ImageOps.exif_transpose(im).convert("RGB")
            clean.info.clear()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise ValueError("Use a single valid PNG or JPEG, 32–3000 px per side and ≤5 MP.") from None
    engine = status()
    text = ""
    if engine != "Unavailable":
        buf = io.BytesIO()
        clean.save(buf, "PNG")
        try:
            text = windows(buf.getvalue())
        except Exception:
            engine = "Unavailable · OCR failed"
    clean.thumbnail((420, 260))
    buf = io.BytesIO()
    clean.save(buf, "PNG")
    return dict(source=source, engine=engine, thumbnail=base64.b64encode(buf.getvalue()).decode(),
                text=text, candidates=[line for line in text.splitlines() if re.search(r"\d", line)][:20],
                limits="Candidate text only. Check unclear characters against the original. Off-screen fields, "
                       "authority and causes are unknown. Visibility cannot establish absence from Jira.",
                next="Compare structured worklogs, daily reports and financial evidence. No records changed.")
