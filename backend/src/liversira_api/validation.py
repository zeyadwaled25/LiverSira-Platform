"""Checks run on an image before it is sent to the image model.

Each check says what it found and whether it is a fixed rule or a heuristic:

- ``file``: a readable JPG or PNG (fixed rule).
- ``resolution``: the image is large enough to show a lesion (fixed rule on pixel size).
- ``colour``: the share of strongly coloured pixels, computed by the image model's own function and
  limit (``liversira_ai.cv.calipers.colored_fraction`` and ``MAX_COLORED_FRACTION``: channel spread
  >= 60, at most 0.5%), imported through the AI adapter rather than copied (audit F-08). Above it
  the frame is Doppler or colour CEUS, which the model does not accept, so the image is refused.
- ``sharpness``: variance of the Laplacian (heuristic), the lower of the whole image's and the
  imaged tissue's alone (overlay text and calipers clipped), so that sharp annotations cannot hide
  a blurred scan. Low means blurred or smoothed. Very low is refused.
- ``exposure``: brightness and contrast of the imaged area (heuristic).
- ``layout``: whether the frame looks like a B-mode scan (heuristic). Ultrasound tissue is speckled
  everywhere, so large smooth bright areas (photos, documents, screenshots, X-rays, drawings) or
  large white areas are refused. No scan background in the corners (a zoomed or cropped frame) or
  two images side by side only warn. It cannot reliably tell ultrasound from CT or MRI.
- ``liver``: no model in this project checks which organ is shown. The check is automatic and follows
  the ``layout`` check: a frame that looks like a B-mode scan passes it (the doctor uploads it as a liver
  scan, and the models were trained on liver scans only); a zoomed, cropped or two-panel frame warns.

The heuristic thresholds were tuned on SMC-LUD (5,385 frames of ``original_data``, the clean and the
caliper sets), on blurred, downscaled and cropped copies of 360 of them, and on photos, documents
and MRI slices; ``docs/image-checks-calibration.md`` has the numbers. A threshold that refuses was
set below every sharp SMC-LUD frame but a handful, so refusals are rare on real scans.

The colour check is the model's own rule. Every other check is a Platform pre-check, versioned as
``IMAGE_CHECKS_VERSION`` and recorded with each AI inference (``ai_inferences.input_validation``).
"""

import io
import warnings
from typing import Any, Literal

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from liversira_api.ai.adapter import colour_rule

IMAGE_CHECKS_VERSION = "image_checks_v1"
Status = Literal["pass", "warn", "fail", "manual"]  # "manual" is no longer used (liver is automatic)

FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg"}
MAX_PIXELS = 40_000_000
MIN_SIDE = 128  # below: refused
GOOD_SIDE = 224  # the model's input size; below: warned
_ai_colored_fraction, MAX_COLORED_FRACTION = colour_rule()
# Laplacian variance on the 512 px grey image (the lower of the whole image's and the tissue's).
# SMC-LUD: 1 of 5,385 frames is under BLUR_FAIL, 39 under BLUR_WARN; a Gaussian blur of 2 px puts
# 89% of them under BLUR_FAIL and all of them under BLUR_WARN.
BLUR_FAIL = 12.0
BLUR_WARN = 25.0
TRIM = 1.0  # percent of the tissue's Laplacian values clipped at each end: overlay text and calipers
MIN_TISSUE_PIXELS = 500  # fewer: the tissue alone is not measured
DARK = 20  # grey level of the background around an ultrasound scan
FLAT_VARIANCE = 4.0  # 5 x 5 neighbourhood: grey-level std under 2 is a smooth area
BACKGROUND = 80  # a smooth area darker than this is scan background (black or dark grey)
MAX_FLAT_BRIGHT = 0.08  # smooth areas brighter than BACKGROUND; SMC-LUD maximum 0.05
MAX_BRIGHT_SHARE = 0.12  # pixels above 235; SMC-LUD maximum 0.07
MIN_CORNER_BACKGROUND = 0.15  # share of the corners that is scan background; under it: zoomed or cropped


def colored_fraction(rgb: np.ndarray) -> float:
    """Share of strongly coloured pixels: the image model's own colour check.

    The model applies it to the EXIF-oriented RGB image after its near-black clamp, which is off in
    v1 preprocessing (``BLACK_CLAMP = 0``), so the same input gives the same value here."""
    return float(_ai_colored_fraction(rgb))


def laplacian_variance(grey: np.ndarray) -> float:
    g = grey.astype(np.float32)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def tissue_laplacian_variance(grey: np.ndarray) -> float | None:
    """Laplacian variance inside the imaged tissue only, away from the background and the fan's edge,
    with the extreme 1% at each end clipped so that text or calipers drawn over the tissue do not
    count. None when too little tissue is left to measure."""
    t = (grey >= DARK) & (grey <= 235)
    inner = t[1:-1, 1:-1] & t[:-2, 1:-1] & t[2:, 1:-1] & t[1:-1, :-2] & t[1:-1, 2:]
    for _ in range(2):
        inner[1:-1, 1:-1] &= inner[:-2, 1:-1] & inner[2:, 1:-1] & inner[1:-1, :-2] & inner[1:-1, 2:]
    if inner.sum() < MIN_TISSUE_PIXELS:
        return None
    g = grey.astype(np.float32)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    values = lap[inner]
    low, high = np.percentile(values, [TRIM, 100 - TRIM])
    return float(np.clip(values, low, high).var())


def sharpness(grey: np.ndarray) -> float:
    tissue = tissue_laplacian_variance(grey)
    whole = laplacian_variance(grey)
    return whole if tissue is None else min(whole, tissue)


def local_variance(grey: np.ndarray, radius: int = 2) -> np.ndarray:
    """Grey-level variance over each pixel's (2 radius + 1)^2 neighbourhood, edges repeated."""
    k = 2 * radius + 1
    g = np.pad(grey.astype(np.float64), radius + 1, mode="edge")

    def box(a: np.ndarray) -> np.ndarray:
        c = a.cumsum(0).cumsum(1)
        return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k])[: grey.shape[0], : grey.shape[1]] / (k * k)

    mean = box(g)
    return box(g * g) - mean * mean


def smooth_areas(grey: np.ndarray) -> tuple[float, float]:
    """(share of the image that is smooth and bright, share of the corners that is scan background).

    B-mode tissue is speckled everywhere; the only smooth areas of a scan are its dark background."""
    flat = local_variance(grey) < FLAT_VARIANCE
    dark = grey < BACKGROUND
    background = flat & dark
    h, w = grey.shape
    ch, cw = max(h // 6, 1), max(w // 6, 1)
    corners = np.concatenate([background[:ch, :cw].ravel(), background[:ch, -cw:].ravel(),
                              background[-ch:, :cw].ravel(), background[-ch:, -cw:].ravel()])
    return float((flat & ~dark).mean()), float(corners.mean())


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

    sharp = sharpness(grey)
    if sharp < BLUR_FAIL:
        checks.append(_check("sharpness", "fail", True, round(sharp, 1),
                             "The image is too blurred for the model. Upload the original saved frame, not a "
                             "photo of the screen or a resized copy."))
    elif sharp < BLUR_WARN:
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

    bright_share = float((grey > 235).mean())
    flat_bright, corner_background = smooth_areas(grey)
    # A blurred scan is smooth too: when it is already refused for blur, say only that.
    smooth = flat_bright > MAX_FLAT_BRIGHT and sharp >= BLUR_FAIL
    if bright_share > MAX_BRIGHT_SHARE or smooth:
        checks.append(_check("layout", "fail", True, round(flat_bright, 3),
                             "This does not look like a B-mode ultrasound frame: it has large smooth or white "
                             "areas, as a photo, document, screenshot or X-ray has. Upload the scan itself."))
    elif _two_panels(grey):
        checks.append(_check("layout", "warn", True, round(corner_background, 3),
                             "Two images side by side: this is often a CEUS or comparison view. "
                             "Upload a single B-mode frame."))
    elif corner_background < MIN_CORNER_BACKGROUND:
        checks.append(_check("layout", "warn", True, round(corner_background, 3),
                             "No scan background in the corners: the frame looks zoomed or cropped, or it may "
                             "not be ultrasound. Upload the whole frame if you can."))
    else:
        checks.append(_check("layout", "pass", True, round(corner_background, 3),
                             "Looks like an ultrasound frame. This check cannot tell ultrasound from CT or MRI "
                             "for certain."))

    layout = checks[-1]["status"]
    if layout == "pass":
        checks.append(_check("liver", "pass", True, None,
                             "Checked automatically: the frame looks like a B-mode ultrasound scan, as the models "
                             "were trained on. No model checks which organ is shown: upload liver scans only."))
    else:
        checks.append(_check("liver", "warn", True, None,
                             "Checked automatically: the frame does not clearly look like a whole B-mode scan, so "
                             "the organ could not be judged. Upload liver scans only."))
    ok = not any(c["status"] == "fail" for c in checks)
    return {"ok": ok, "checks": checks, "width": image.width, "height": image.height, "format": image.format}
