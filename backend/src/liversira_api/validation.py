"""Checks run on an image before it is sent to the image model.

Each check says what it found and whether it is a fixed rule or a heuristic:

- ``file``: a readable JPG or PNG (fixed rule).
- ``resolution``: the image is large enough to show a lesion (fixed rule on pixel size).
- ``colour``: the share of strongly coloured pixels, with the image model's own rule
  (``liversira_ai.cv.calipers.colored_fraction``: channel spread >= 60, at most 0.5%). Above it the
  frame is Doppler or colour CEUS, which the model does not accept, so the image is refused.
- ``sharpness``: variance of the Laplacian (heuristic). Low means blurred or smoothed.
- ``exposure``: brightness and contrast of the imaged area (heuristic).
- ``layout``: whether the frame looks like an ultrasound scan (heuristic): a dark background
  around the scan, no large saturated areas, no side-by-side panels. It catches photos, documents
  and cropped frames, but it cannot reliably tell ultrasound from CT or MRI (a texture measure was
  tried: noisy CT scores like ultrasound speckle), so it warns and never refuses.
- ``liver``: no model in this project checks which organ is shown, so the user confirms it.

Only ``file``, ``resolution`` (very small) and ``colour`` can refuse an image. The thresholds of the
heuristics were set on synthetic frames, not tuned on SMC-LUD, so they only warn.
"""

import io
import warnings
from typing import Any, Literal

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

Status = Literal["pass", "warn", "fail", "manual"]

FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg"}
MAX_PIXELS = 40_000_000
MIN_SIDE = 128  # below: refused
GOOD_SIDE = 224  # the model's input size; below: warned
MAX_COLORED_FRACTION = 0.005  # liversira_ai.cv.calipers.MAX_COLORED_FRACTION
COLOR_SPREAD = 60
BLUR_VARIANCE = 25.0  # Laplacian variance on the 512 px grey image
DARK = 20  # grey level of the background around an ultrasound scan
MIN_DARK_SHARE = 0.08
MAX_BRIGHT_SHARE = 0.12


def colored_fraction(rgb: np.ndarray) -> float:
    """Share of strongly coloured pixels: the same rule as the image model's colour check."""
    rgb = rgb.astype(np.int16)
    return float(((rgb.max(2) - rgb.min(2)) >= COLOR_SPREAD).mean())


def laplacian_variance(grey: np.ndarray) -> float:
    g = grey.astype(np.float32)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def _two_panels(grey: np.ndarray) -> bool:
    """A wide frame whose middle column is dark from top to bottom: two images side by side."""
    h, w = grey.shape
    if w < 1.6 * h:
        return False
    middle = grey[:, int(w * 0.45):int(w * 0.55)]
    columns = (middle < DARK).mean(axis=0)
    left, right = grey[:, : int(w * 0.45)], grey[:, int(w * 0.55):]
    return bool(columns.max() > 0.97 and (left >= DARK).mean() > 0.2 and (right >= DARK).mean() > 0.2)


def _check(check_id: str, status: Status, heuristic: bool, value: float | None = None,
           message: str = "") -> dict[str, Any]:
    return {"id": check_id, "status": status, "heuristic": heuristic, "value": value, "message": message}


def open_image(data: bytes) -> Image.Image | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            if image.format not in FORMATS or image.width * image.height > MAX_PIXELS:
                return None
            image.load()
            return image
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        return None


def validate_image(data: bytes) -> dict[str, Any]:
    """Run the checks. ``ok`` is False when any check fails; warnings do not stop the analysis."""
    image = open_image(data)
    if image is None:
        checks = [_check("file", "fail", False, message="This file could not be used. Upload a JPG or PNG image.")]
        return {"ok": False, "checks": checks, "width": None, "height": None, "format": None}

    checks = [_check("file", "pass", False, message=f"{image.format} image, {image.width} x {image.height} pixels.")]
    side = min(image.size)
    if side < MIN_SIDE:
        checks.append(_check("resolution", "fail", False, side,
                             f"The image is too small ({image.width} x {image.height}). Use the original file "
                             f"from the scanner, at least {MIN_SIDE} pixels on each side."))
    elif side < GOOD_SIDE:
        checks.append(_check("resolution", "warn", False, side,
                             f"The image is small ({image.width} x {image.height}); detail may be lost."))
    else:
        checks.append(_check("resolution", "pass", False, side, "Large enough for the model."))

    rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
    colored = colored_fraction(rgb)
    if colored > MAX_COLORED_FRACTION:
        checks.append(_check("colour", "fail", False, round(colored, 4),
                             "Colour found in the image: this looks like a Doppler or CEUS image. "
                             "The model accepts B-mode (grey-scale) images only."))
    else:
        checks.append(_check("colour", "pass", False, round(colored, 4),
                             "Grey-scale, as a B-mode image is. No Doppler colour found."))

    small = Image.fromarray(rgb).convert("L")
    small.thumbnail((512, 512))
    grey = np.asarray(small)
    tissue = grey[grey >= DARK]

    sharp = laplacian_variance(grey)
    if sharp < BLUR_VARIANCE:
        checks.append(_check("sharpness", "warn", True, round(sharp, 1),
                             "The image looks blurred or smoothed. Use the original saved image if you can."))
    else:
        checks.append(_check("sharpness", "pass", True, round(sharp, 1), "No strong blur found."))

    mean = float(tissue.mean()) if tissue.size else 0.0
    spread = float(tissue.std()) if tissue.size else 0.0
    if tissue.size < grey.size * 0.05 or mean < 35 or mean > 215 or spread < 10:
        checks.append(_check("exposure", "warn", True, round(spread, 1),
                             "The image is very dark, very bright or has little contrast."))
    else:
        checks.append(_check("exposure", "pass", True, round(spread, 1), "Brightness and contrast look usable."))

    dark_share = float((grey < DARK).mean())
    bright_share = float((grey > 235).mean())
    if _two_panels(grey):
        checks.append(_check("layout", "warn", True, None,
                             "Two images side by side: this is often a CEUS or comparison view. "
                             "Upload a single B-mode frame."))
    elif dark_share < MIN_DARK_SHARE or bright_share > MAX_BRIGHT_SHARE:
        checks.append(_check("layout", "warn", True, round(dark_share, 3),
                             "This does not look like an ultrasound frame (no dark background around the scan, "
                             "or large white areas). It may be CT, MRI, X-ray, a photo or a cropped image."))
    else:
        checks.append(_check("layout", "pass", True, round(dark_share, 3),
                             "Looks like an ultrasound frame. This check cannot tell ultrasound from CT or MRI "
                             "for certain."))

    checks.append(_check("liver", "manual", False, None,
                         "No model here checks which organ is shown. Confirm that the image shows the liver."))
    ok = not any(c["status"] == "fail" for c in checks)
    return {"ok": ok, "checks": checks, "width": image.width, "height": image.height, "format": image.format}
