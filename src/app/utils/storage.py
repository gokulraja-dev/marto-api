import asyncio
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError


PROJECT_ROOT = Path(__file__).resolve().parents[3]
MEDIA_ROOT = PROJECT_ROOT / "media"

MAX_IMAGE_SIZE = 5 * 1024 * 1024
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
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image size must not exceed 5 MB",
        )

    try:
        with Image.open(BytesIO(content)) as image:
            image_format = image.format

            if image_format not in ALLOWED_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only JPEG, PNG and WebP images are allowed",
                )

            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image dimensions are too large",
                )

            image.verify()

    except HTTPException:
        raise

    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image",
        )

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

    await asyncio.to_thread(
        file_path.parent.mkdir,
        parents=True,
        exist_ok=True,
    )

    await asyncio.to_thread(file_path.write_bytes, content)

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
