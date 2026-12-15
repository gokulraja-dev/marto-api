import asyncio
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("uploads")


def _reject(code: int, detail: str, reason: str, owner_id: int, image_type: str) -> HTTPException:
    # Log the reason and identifiers only, never file contents or client-supplied filenames.
    logger.warning(
        "upload.rejected",
        extra={"reason": reason, "owner_id": owner_id, "image_type": image_type},
    )
    return HTTPException(status_code=code, detail=detail)


PROJECT_ROOT = Path(__file__).resolve().parents[3]
MEDIA_ROOT = Path(settings.MEDIA_ROOT) if settings.MEDIA_ROOT else PROJECT_ROOT / "media"

MAX_IMAGE_SIZE = 15 * 1024 * 1024  # keep in step with marto-web `lib/image-upload.ts` and the Nginx limit
MAX_IMAGE_PIXELS = 25_000_000

ALLOWED_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
}

async def save_uploaded_image(
    file: UploadFile,
    owner_id: int,
    image_type: str,
) -> str:

    if image_type not in {"logo", "gallery", "products", "domains"}:
        raise ValueError("Invalid image type")

    content = await file.read(MAX_IMAGE_SIZE + 1)

    if not content:
        raise _reject(400, "Uploaded file is empty", "empty", owner_id, image_type)

    if len(content) > MAX_IMAGE_SIZE:
        raise _reject(413, "Image size must not exceed 15 MB", "too_large", owner_id, image_type)

    try:
        with Image.open(BytesIO(content)) as image:
            image_format = image.format

            if image_format not in ALLOWED_FORMATS:
                raise _reject(
                    400,
                    "Only JPEG, PNG and WebP images are allowed",
                    "format_not_allowed",
                    owner_id,
                    image_type,
                )

            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise _reject(
                    400, "Image dimensions are too large", "dimensions", owner_id, image_type
                )

            image.verify()

    except HTTPException:
        raise

    except (UnidentifiedImageError, OSError, ValueError):
        raise _reject(400, "Invalid or corrupted image", "corrupt", owner_id, image_type)

    extension = ALLOWED_FORMATS[image_format]

    if image_type == "domains":
        relative_path = (
            Path("domains")
            / str(owner_id)
            / f"{uuid4().hex}{extension}"
        )
    else:
        relative_path = (
            Path("sellers")
            / str(owner_id)
            / image_type
            / f"{uuid4().hex}{extension}"
        )

    file_path = MEDIA_ROOT / relative_path

    try:
        await asyncio.to_thread(
            file_path.parent.mkdir,
            parents=True,
            exist_ok=True,
        )

        await asyncio.to_thread(file_path.write_bytes, content)
    except OSError as exc:
        logger.error(
            "upload.storage_failed",
            extra={"owner_id": owner_id, "image_type": image_type, "error_type": type(exc).__name__},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not store the image",
        )

    return f"/media/{relative_path.as_posix()}"



async def delete_stored_image(image_url: str) -> None:

    if not image_url.startswith("/media/"):
        return

    relative_path = image_url.removeprefix("/media/")

    if ".." in Path(relative_path).parts:
        return

    file_path = (MEDIA_ROOT / relative_path).resolve()

    if not file_path.is_relative_to(MEDIA_ROOT.resolve()):
        return

    await asyncio.to_thread(file_path.unlink, missing_ok=True)
