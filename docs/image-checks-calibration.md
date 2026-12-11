# Image checks: calibration on SMC-LUD

The `sharpness` and `layout` checks in `backend/src/liversira_api/validation.py` were first set on
synthetic frames and could only warn. This note records how they were tuned on real ultrasound
frames so that they can refuse an image, and what they do now. Measured on 11 December 2026 with
`backend/scripts/calibrate_image_checks.py`, which runs the same `validate_image` as the API.

## Data

- **Real frames**: all 5,385 images of SMC-LUD `original_data` (2,656 clean frames, 2,729 with
  calipers; HCC and hemangioma), from the LiverSira-AI data folder, read only. 44 of them are
  Doppler or colour CEUS and are refused by the colour check, as before.
- **Damaged copies**: 356 of those frames chosen at random (seed 0), each blurred, downscaled,
  compressed, cropped or enlarged as listed in the table below.
- **Not ultrasound**: 22 grey-scale photos, documents, drawings and microscopy images, 10 brain MRI
  slices and a CT phantom (scikit-image's sample images). The colour versions are refused by the
  colour check already, so only grey versions count here.
- **Demo images**: the 4 seeded presentation cases (`hcc-1`, `hcc-2`, `hemangioma-1`,
  `hemangioma-2`) and `live-1`: all pass every check; `doppler` is refused for colour.

## What changed

| Check | Before | Now |
|---|---|---|
| `sharpness` | Laplacian variance of the whole image; warn under 25; never refused | The lower of the whole image's and the tissue's own Laplacian variance (background, fan edge and the top and bottom 1% of values, i.e. text and calipers, left out). **Refused under 12**, warned under 25 |
| `layout` | Dark (< 20) share of the image under 8% or white share over 12%: warn | **Refused** when smooth bright areas cover over 8% of the image (B-mode tissue is speckled everywhere; real frames reach 5% at most) or white over 12% (real maximum 7%). **Warned** when the corners hold under 15% scan background (zoomed or cropped) or the image is two side-by-side panels |

Why these measures:

- On real frames, scanner text and caliper marks are the sharpest thing in the image. With the
  whole-image measure, a frame blurred by 3 px with the scanner's text drawn back on it scored
  5,360 and passed; the tissue measure scores 2.3 and refuses it.
- The old frame check took "dark" as grey level < 20. Several scanners in SMC-LUD use a dark grey
  background (about 40), so 5.4% of real frames were warned as "not ultrasound". The new check
  looks for smooth areas of any dark grey.

## Results with the new thresholds

| Frames | n | sharpness refused | sharpness warned | layout refused | layout warned | refused (any check) | every check passed |
|---|---|---|---|---|---|---|---|
| SMC-LUD, all | 5,385 | 0.02% (1) | 0.7% (38) | 0 | 0.6% (34) | 0.8% (45, 44 of them Doppler) | 97.9% |
| SMC-LUD, B-mode only | 5,341 | 0.02% (1) | 0.7% (38) | 0 | 0.6% (34) | **0.02% (1)** | 98.7% |
| clean frames | 2,656 | 0 | 0.9% | 0 | 0.6% | 0.5% (Doppler only) | 98.1% |
| caliper frames | 2,729 | 0.04% (1) | 0.5% | 0 | 0.7% | 1.1% | 97.7% |
| Gaussian blur 1 px | 356 | 7.9% | 39.0% | 0.3% | 0.3% | 9.0% | 52.8% |
| Gaussian blur 1.5 px | 356 | 55.9% | 34.0% | 0 | 0 | 55.9% | 10.1% |
| Gaussian blur 2 px | 356 | **89.0%** | 11.0% | 0 | 0 | 89.0% | 0 |
| Gaussian blur 3 px | 356 | **100%** | 0 | 0 | 0 | 100% | 0 |
| Gaussian blur 5 px | 355 | **100%** | 0 | 0 | 0 | 100% | 0 |
| box blur 3 px (motion) | 355 | 90.7% | 9.3% | 0 | 0 | 90.7% | 0 |
| downscaled 4x and back | 355 | 90.7% | 9.3% | 0 | 0 | 90.7% | 0 |
| JPEG quality 10 | 355 | 0 | 0 | 2.3% | 0 | 2.8% | 97.2% |
| cropped to the middle 50%, enlarged | 355 | 51.3% | 32.7% | 0 | 50.7% | 51.3% | 3.4% |
| cropped to the middle 70%, enlarged | 355 | 4.5% | 33.0% | 0.6% | 27.3% | 5.6% | 47.6% |
| enlarged 2x (larger export) | 355 | 0 | 1.4% | 0 | 0.3% | 0.8% | 97.5% |

The one refused B-mode frame, `HCC_caliper/HCC_150/8b1258a9-….jpg`, is a small zoomed crop
enlarged by the scanner, visibly soft (sharpness 10.1).

With the old checks the same real frames got no refusal for blur or layout, blur warnings on 0.2%
and "not ultrasound" warnings on 5.4%; blurred copies were only ever warned, never refused.

**Not ultrasound (grey-scale)**: 15 of 22 photos, documents and drawings are refused (14 for
smooth or white areas, 1 as blurred), 5 are warned (fine textures such as grass, gravel, coins, a sign, a stained tissue
slide: no background in the corners), 2 pass (a dark coffee-cup photo, a deep-sky photo). The
CT phantom is refused (no texture). The 10 brain MRI slices pass with a sharpness warning only.

## Limits

- **CT and MRI**: these have a dark background and no colour, like ultrasound. No simple measure
  here separates them; the check says so, and the user still confirms the organ.
- **Crops**: SMC-LUD itself holds zoomed frames with tissue up to the edges (about 1%), and the
  model was trained with random crops, so a cropped frame is warned, not refused. Tight crops are
  often refused anyway, as the enlargement blurs them.
- **Heavy JPEG** compression adds block edges and is not detected as blur.
- The thresholds come from one dataset from one hospital's scanners; other scanners may sit
  differently. Re-run the script on new frames before relying on a change.

## Reproduce

From `backend/`:

    python scripts/calibrate_image_checks.py "<LiverSira-AI>/data/raw/cv/SMC-LUD/original_data" --sample 360
