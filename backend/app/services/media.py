"""Uploading and serving the pictures of dishes and stalls.

A vendor uploads one photo per dish and one per stall. The server checks
that the file really is an image, re-encodes it, and writes two sizes:

* a **thumbnail** (320 px) for the phone grid,
* a **full** size (960 px) for the larger views.

Re-encoding is what "resize once" means: the cost is paid here, on the
machine doing the upload, and never on the customer's phone. It also throws
away the EXIF block and anything else hidden in the original file.

The images are stored under ``backend/media/`` and served at ``/media/``.
The database keeps the *base* path -- ``/media/menu-items/<uuid>`` -- and the
concrete file is the base plus a size suffix. That convention lives here and
in ``frontend/src/api/media.ts``, and it is written down in docs/api.md.
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.errors import ValidationError

#: The widths every uploaded photo is written at.
SIZES = (320, 960)

#: The content types that are accepted.
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

#: The kinds of picture the app stores, and the folder each one goes in.
KIND_FOLDERS = {
    "menu-item": "menu-items",
    "stall": "stalls",
}

#: The public prefix the files are served under.
MEDIA_PREFIX = "/media"


def _settings():
    return get_settings()


def _folder_for(kind: str) -> Path:
    """The directory the files of one kind go in."""
    if kind not in KIND_FOLDERS:
        raise ValidationError("Unknown kind of picture.")
    folder = _settings().media_path / KIND_FOLDERS[kind]
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def sizes_for(image_url: str | None) -> list[str]:
    """The concrete file URLs for a stored picture.

    A local picture has two sizes; anything else (an external URL, say) is
    used exactly as it is.
    """
    if not image_url:
        return []
    if not image_url.startswith(f"{MEDIA_PREFIX}/"):
        return [image_url]
    return [f"{image_url}-{width}.jpg" for width in SIZES]


def _decode(upload: bytes) -> Image.Image:
    """Open the upload as an image, or refuse it."""
    if not upload:
        raise ValidationError("The file is empty.")
    if len(upload) > _settings().max_upload_bytes:
        limit_mb = _settings().max_upload_bytes // (1024 * 1024)
        raise ValidationError(f"The file is too large. The limit is {limit_mb} MB.")

    try:
        image = Image.open(io.BytesIO(upload))
        image.load()
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ValidationError("That file is not an image we can read.") from error

    # The orientation the camera recorded, so the photo is not sideways.
    image = ImageOps.exif_transpose(image)

    # A transparent background would turn black in a JPEG, so it is flattened
    # onto white first.
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[-1])
        return background
    return image.convert("RGB")


def _write(image: Image.Image, path: Path) -> None:
    """Write one resized copy of the picture."""
    ratio = min(1.0, SIZES[-1] / image.width) if image.width else 1.0
    width = max(1, int(image.width * ratio))
    resized = image.resize((width, image.height), Image.LANCZOS)

    for size in SIZES:
        copy = resized if resized.width <= size else resized.resize(
            (size, max(1, int(resized.height * size / resized.width))), Image.LANCZOS
        )
        copy.save(path.with_name(f"{path.stem}-{size}.jpg"), format="JPEG", quality=82, optimize=True)


def save_upload(kind: str, upload: bytes) -> str:
    """Store an uploaded picture and return its base URL.

    The filename is a fresh UUID: the name the browser sent is never used,
    because it is a path-traversal vector and two uploads of "photo.jpg"
    would collide.
    """
    image = _decode(upload)
    identifier = uuid.uuid4().hex
    base = f"{MEDIA_PREFIX}/{KIND_FOLDERS[kind]}/{identifier}"

    folder = _folder_for(kind)
    _write(image, folder / f"{identifier}.jpg")
    return base


def delete_upload(image_url: str | None) -> None:
    """Remove a stored picture and both of its sizes."""
    if not image_url or not image_url.startswith(f"{MEDIA_PREFIX}/"):
        return

    # The URL is "/media/<folder>/<uuid>", so the files are the two
    # suffixed names next to it.
    relative = image_url[len(MEDIA_PREFIX) + 1 :]
    folder_name, _, identifier = relative.rpartition("/")
    if not folder_name or not identifier:
        return

    folder = _settings().media_path / folder_name
    for size in SIZES:
        candidate = folder / f"{identifier}-{size}.jpg"
        try:
            candidate.unlink(missing_ok=True)
        except OSError:  # pragma: no cover - the file is already gone
            pass


def set_image(model, kind: str, upload: bytes) -> str:
    """Attach a new picture to a menu item or a stall, replacing the old one."""
    previous = getattr(model, "image_url", None)
    base = save_upload(kind, upload)
    model.image_url = base
    delete_upload(previous)
    return base


def clear_image(model) -> None:
    """Remove the picture from a menu item or a stall."""
    previous = getattr(model, "image_url", None)
    if previous:
        model.image_url = None
        delete_upload(previous)
