"""Where case images are kept (audit Slice 2, R-DP-01).

``ImageStorage`` is the seam for object storage with short-lived signed URLs later (Slice 10);
today ``DatabaseStorage`` keeps the bytes in ``image_assets.data``. Images are never served from a
public URL: only ``GET /api/cases/{id}/image``, to the case's owner, with ``Cache-Control: no-store``.
"""

import hashlib
import io
from dataclasses import dataclass
from typing import Protocol

from PIL import Image, ImageOps

from liversira_api.models import Case, ImageAsset


@dataclass
class StoredImage:
    data: bytes
    media_type: str


class ImageStorage(Protocol):
    backend: str

    def save(self, case: Case, data: bytes, media_type: str, original_sha256: str, uploader_id: int | None,
             metadata_stripped: bool, width: int | None, height: int | None) -> ImageAsset: ...

    def load(self, case: Case) -> StoredImage | None: ...


class DatabaseStorage:
    backend = "database"

    def save(self, case: Case, data: bytes, media_type: str, original_sha256: str, uploader_id: int | None,
             metadata_stripped: bool, width: int | None, height: int | None) -> ImageAsset:
        case.asset = ImageAsset(storage_backend=self.backend, media_type=media_type, original_sha256=original_sha256,
                                stored_sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data), width=width,
                                height=height, metadata_stripped=metadata_stripped, uploaded_by_id=uploader_id,
                                data=data)
        return case.asset

    def load(self, case: Case) -> StoredImage | None:
        if case.asset is not None and case.asset.data is not None:
            return StoredImage(case.asset.data, case.asset.media_type)
        if case.image_data is not None:  # saved before migration 0003 copied it
            return StoredImage(case.image_data, case.image_type)
        return None


def strip_metadata(image: Image.Image) -> tuple[bytes, int, int]:
    """Re-encode an image without EXIF, XMP, ICC or text chunks, its EXIF orientation applied.

    PNG stays lossless. JPEG is re-encoded at quality 95 with no chroma subsampling: the pixels can
    change very slightly, so the hash of the original upload (the one the model read) is kept apart.
    """
    fmt = image.format
    clean = ImageOps.exif_transpose(image)
    if fmt == "JPEG" and clean.mode not in ("RGB", "L"):
        clean = clean.convert("RGB")
    # A fresh image from the pixels only: no .info (text chunks, dpi, icc_profile, exif) travels along.
    bare = Image.frombytes(clean.mode, clean.size, clean.tobytes())
    if clean.mode == "P":
        bare.putpalette(clean.getpalette())
    buf = io.BytesIO()
    if fmt == "JPEG":
        bare.save(buf, format="JPEG", quality=95, subsampling=0)
    else:
        bare.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), bare.width, bare.height


def get_storage() -> ImageStorage:
    return DatabaseStorage()
