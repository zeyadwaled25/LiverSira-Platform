"""Measure how the image checks treat real ultrasound frames and damaged copies of them.

    python scripts/calibrate_image_checks.py "<LiverSira-AI>/data/raw/cv/SMC-LUD/original_data"
    python scripts/calibrate_image_checks.py <folder> --sample 360   # also blurred, cropped, ... copies

Every JPG or PNG under the folder goes through ``validate_image``, the same code as
``POST /api/cases/validate``. With --sample, that many frames (a fixed random choice) are also
damaged in each way below and checked again. The output is a Markdown table of the share of
frames each check refuses or warns about, and the list of B-mode frames that are refused.
Run it from backend/ after changing a threshold in ``liversira_api/validation.py``.
"""

import argparse
import collections
import io
import random
import sys
from pathlib import Path

from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from liversira_api.validation import validate_image  # noqa: E402


def _jpeg(image: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "JPEG", quality=quality)
    return Image.open(io.BytesIO(buf.getvalue()))


def _crop(image: Image.Image, keep: float) -> Image.Image:
    """The middle of the frame (a little below centre, where the liver is), enlarged back."""
    w, h = image.size
    cw, ch = int(w * keep), int(h * keep)
    left, top = (w - cw) // 2, int((h - ch) * 0.6)
    return image.crop((left, top, left + cw, top + ch)).resize((w, h), Image.BICUBIC)


DAMAGE = {
    "gaussian blur 1 px": lambda im: im.filter(ImageFilter.GaussianBlur(1)),
    "gaussian blur 1.5 px": lambda im: im.filter(ImageFilter.GaussianBlur(1.5)),
    "gaussian blur 2 px": lambda im: im.filter(ImageFilter.GaussianBlur(2)),
    "gaussian blur 3 px": lambda im: im.filter(ImageFilter.GaussianBlur(3)),
    "gaussian blur 5 px": lambda im: im.filter(ImageFilter.GaussianBlur(5)),
    "box blur 3 px (motion)": lambda im: im.filter(ImageFilter.BoxBlur(3)),
    "downscaled 4x and back": lambda im: im.resize((im.width // 4, im.height // 4), Image.BILINEAR)
    .resize(im.size, Image.BILINEAR),
    "JPEG quality 10": lambda im: _jpeg(im, 10),
    "cropped to the middle 50%": lambda im: _crop(im, 0.5),
    "cropped to the middle 70%": lambda im: _crop(im, 0.7),
    "enlarged 2x (larger export)": lambda im: im.resize((im.width * 2, im.height * 2), Image.BICUBIC),
}


def _png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def _row(name: str, results: list[dict]) -> str:
    n = len(results)
    count = collections.Counter()
    for r in results:
        status = {c["id"]: c["status"] for c in r["checks"]}
        for check in ("sharpness", "layout", "colour"):
            count[check, status[check]] += 1
        count["refused"] += not r["ok"]
        count["all pass"] += all(s in ("pass", "manual") for s in status.values())

    def pct(key) -> str:
        return f"{100 * count[key] / n:.1f}% ({count[key]})"

    cells = [pct(("sharpness", "fail")), pct(("sharpness", "warn")), pct(("layout", "fail")),
             pct(("layout", "warn")), pct(("colour", "fail")), pct("refused"), pct("all pass")]
    return f"| {name} | {n} | " + " | ".join(cells) + " |"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--sample", type=int, default=0, help="frames to damage in each way (0: none)")
    args = parser.parse_args()

    files = sorted(p for p in args.folder.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    if not files:
        sys.exit(f"no JPG or PNG under {args.folder}")
    real = [(p, validate_image(p.read_bytes())) for p in files]

    print("| Frames | n | sharpness refused | sharpness warned | layout refused | layout warned "
          "| colour refused | refused (any check) | every check passed |")
    print("|---|---|---|---|---|---|---|---|---|")
    print(_row("all frames", [r for _, r in real]))
    bmode = [(p, r) for p, r in real if next(c for c in r["checks"] if c["id"] == "colour")["status"] == "pass"]
    print(_row("B-mode frames (no colour)", [r for _, r in bmode]))

    if args.sample:
        chosen = files[:]
        random.Random(0).shuffle(chosen)
        images = []
        for p in chosen[: args.sample]:
            with Image.open(p) as im:
                im.load()
                images.append(im.copy())
        for name, damage in DAMAGE.items():
            print(_row(f"sample, {name}", [validate_image(_png(damage(im))) for im in images]))

    refused = [(p, r) for p, r in bmode if not r["ok"]]
    print(f"\nB-mode frames refused: {len(refused)}")
    for p, r in refused:
        failed = {c["id"]: c["value"] for c in r["checks"] if c["status"] == "fail"}
        print(f"- {p.relative_to(args.folder)}: {failed}")


if __name__ == "__main__":
    main()
