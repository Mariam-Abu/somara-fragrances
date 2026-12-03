import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.config import settings
from app.models import User
from app.security import get_current_admin

router = APIRouter(prefix="/admin/uploads", tags=["Admin"])

IMAGE_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "image/webp": (b"RIFF", ".webp"),
}


@router.post("/products", status_code=201)
async def upload_product_image(
    file: UploadFile = File(...),
    _: User = Depends(get_current_admin),
):
    content_type = (file.content_type or "").lower()
    signature_info = IMAGE_SIGNATURES.get(content_type)
    if not signature_info:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP image")

    content = await file.read(settings.max_upload_size_bytes + 1)
    if not content or len(content) > settings.max_upload_size_bytes:
        raise HTTPException(status_code=413, detail="Image must be no larger than 5 MB")
    signature, extension = signature_info
    if not content.startswith(signature):
        raise HTTPException(status_code=415, detail="Image content does not match its file type")
    if content_type == "image/webp" and content[8:12] != b"WEBP":
        raise HTTPException(status_code=415, detail="Image content does not match its file type")

    directory = Path(settings.upload_directory)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(18)}{extension}"
    (directory / filename).write_bytes(content)
    return {"image_url": f"/uploads/{filename}"}
