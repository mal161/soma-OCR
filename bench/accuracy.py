"""Accuracy benchmark: renders pages with known text, damages them the way real scans are damaged, reads them and
reports the character error rate (CER: edits needed / characters in the truth) and the time per page.

    docker build --target test -t soma-ocr:test . && docker run --rm soma-ocr:test python bench/accuracy.py

Compares the pipeline with every improvement off (`baseline`) against the service's defaults (`current`). Pages are
generated in the run (DejaVu fonts), so no binary fixtures are stored. Numbers vary a little between machines;
compare the two columns of one run, not runs on different machines.
"""

from __future__ import annotations

import io
import random
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.ocr import DEFAULT_OPTIONS, OcrOptions, read_document  # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"

LETTER = (
    "Riverside Community Library\n"
    "Reference RL/2026/00451\n\n"
    "The new reading room opens on Saturday 14 March 2026 at 9.30 a.m.\n"
    "Members may borrow up to six books at a time and keep them for\n"
    "three weeks. Books returned late are charged 50 cents per day.\n"
    "Please bring your membership card, number 0047-1182, to the desk.\n"
    "Questions may be sent to the librarian on 0712 345 678."
)
KISWAHILI = (
    "Bustani ya Jamii ya Mto Mweupe\n\n"
    "Bustani itafunguliwa siku ya Jumamosi tarehe 21 Machi.\n"
    "Wakazi wote wanakaribishwa kupanda miti na mboga.\n"
    "Maji yatapatikana kutoka mto ulio karibu, na zana\n"
    "zitagawiwa bila malipo. Mkutano wa kwanza utafanyika\n"
    "saa nne asubuhi katika ukumbi wa shule ya msingi."
)
RECEIPT = [
    ("GREEN LEAF BOOKSHOP", ""),
    ("Receipt No. 004517", ""),
    ("Date 12/03/2026", ""),
    ("Notebook A4 x3", "450.00"),
    ("Blue pens x10", "300.00"),
    ("Atlas of East Africa", "1,250.00"),
    ("Total", "2,000.00"),
    ("Paid cash", "2,000.00"),
]


def _page(text: str, font_path: str = FONT, size: tuple[int, int] = (1700, 1100), font_size: int = 36) -> Image.Image:
    img = Image.new("L", size, 255)
    ImageDraw.Draw(img).multiline_text((110, 110), text, fill=0, font=ImageFont.truetype(font_path, font_size), spacing=18)
    return img


def _receipt() -> tuple[Image.Image, str]:
    img = Image.new("L", (900, 1150), 255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 34)
    y = 90
    for left, right in RECEIPT:
        draw.text((80, y), left, fill=0, font=font)
        if right:
            draw.text((820 - draw.textlength(right, font=font), y), right, fill=0, font=font)
        y += 110
    truth = "\n".join(f"{a} {b}".strip() for a, b in RECEIPT)
    return img, truth


def _shadowed(img: Image.Image) -> Image.Image:
    """A phone photo with a shadow: brightness falls from 100% to about 40% across the page."""
    ramp = Image.linear_gradient("L").rotate(90, expand=True).resize(img.size).point(lambda v: 255 - int(v * 0.6))
    return ImageChops.multiply(img, ramp)


def _noise(size: tuple[int, int], sigma: float, seed: int) -> Image.Image:
    """Gaussian speckle around mid-grey, like Image.effect_noise, but seeded so every run sees the same pages."""
    rng = random.Random(seed)
    return Image.frombytes("L", size, bytes(min(255, max(0, int(rng.gauss(128, sigma)))) for _ in range(size[0] * size[1])))


def _photocopy(img: Image.Image) -> Image.Image:
    """A copy of a copy: soft, speckled, and saved as a heavily compressed JPEG."""
    soft = Image.blend(img.filter(ImageFilter.GaussianBlur(2.2)), _noise(img.size, 80, seed=7), 0.22)
    buf = io.BytesIO()
    soft.save(buf, "JPEG", quality=25)
    return Image.open(io.BytesIO(buf.getvalue())).convert("L")


DAMAGE = {
    "clean": lambda im: im,
    "upside down": lambda im: im.rotate(180, expand=True),
    "sideways (90)": lambda im: im.rotate(90, expand=True, fillcolor=255),
    "sideways (270)": lambda im: im.rotate(270, expand=True, fillcolor=255),
    "tilted 3 degrees": lambda im: im.rotate(3, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC),
    "tilted -6 degrees": lambda im: im.rotate(-6, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC),
    "faint print": lambda im: im.point(lambda v: 150 + int(v * 105 / 255)),
    "shadow": _shadowed,
    "blur and noise": lambda im: Image.blend(im.filter(ImageFilter.GaussianBlur(1.6)), _noise(im.size, 60, seed=3), 0.18),
    "low resolution": lambda im: im.resize((im.width // 2, im.height // 2), Image.Resampling.BILINEAR),
    "small print": lambda im: im.resize((int(im.width * 0.38), int(im.height * 0.38)), Image.Resampling.BILINEAR),
    "photocopy": _photocopy,
}


def _cer(truth: str, got: str) -> float:
    a, b = " ".join(truth.split()), " ".join(got.split())
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / max(len(a), 1)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def cases() -> list[tuple[str, str, Image.Image, str]]:
    receipt, receipt_truth = _receipt()
    docs = [("letter (eng)", "eng", _page(LETTER), LETTER), ("Kiswahili (swa)", "swa", _page(KISWAHILI, SERIF), KISWAHILI), ("receipt (eng)", "eng", receipt, receipt_truth)]
    return [(f"{doc}, {damage}", langs, fn(img), truth) for doc, langs, img, truth in docs for damage, fn in DAMAGE.items()]


def run(options: OcrOptions) -> list[tuple[str, float, float, float]]:
    rows = []
    for name, langs, img, truth in cases():
        data = _png(img)
        started = time.perf_counter()
        result = read_document(data, "png", langs, 20, options=options)
        rows.append((name, _cer(truth, result.text), result.confidence, time.perf_counter() - started))
    return rows


def main() -> None:
    baseline = run(replace(DEFAULT_OPTIONS, orient=False, deskew=False, normalize=False))
    current = run(DEFAULT_OPTIONS)
    print(f"Options now: {DEFAULT_OPTIONS}\n")
    print("| Case | CER before | CER now | Confidence before → now | Seconds before → now |")
    print("|---|---:|---:|---:|---:|")
    for (name, c0, k0, t0), (_, c1, k1, t1) in zip(baseline, current):
        print(f"| {name} | {c0:.1%} | {c1:.1%} | {k0:.0f} → {k1:.0f} | {t0:.1f} → {t1:.1f} |")
    mean = lambda rows, i: statistics.mean(r[i] for r in rows)  # noqa: E731
    clean = [i for i, r in enumerate(baseline) if r[0].endswith("clean")]
    print(
        f"\n**Mean CER {mean(baseline, 1):.1%} → {mean(current, 1):.1%}**; "
        f"clean pages {statistics.mean(baseline[i][1] for i in clean):.1%} → {statistics.mean(current[i][1] for i in clean):.1%}; "
        f"mean time {mean(baseline, 3):.1f}s → {mean(current, 3):.1f}s per page."
    )


if __name__ == "__main__":
    main()
