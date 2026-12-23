from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.user_profile import ProfileFields, ProfileResponse, ProfileUpdate

router = APIRouter(prefix="/users/me", tags=["users"])


def _response(user: User, profile: UserProfile | None) -> ProfileResponse:
    fields = ProfileFields.model_validate(profile) if profile else ProfileFields()
    return ProfileResponse(user_id=user.id, email=user.email, display_name=user.display_name,
                           **fields.model_dump())


@router.get("/profile")
def get_profile(
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> ProfileResponse:
    return _response(user, db.get(UserProfile, user.id))


@router.patch("/profile")
def update_profile(
    body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> ProfileResponse:
    # Serialize concurrent first saves and partial preference changes on PostgreSQL.
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    profile = db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id, report_settings={})
        db.add(profile)

    previous = profile.avatar_url
    changes = body.model_dump(mode="json", exclude_unset=True)
    if "display_name" in changes:
        user.display_name = changes.pop("display_name")
    if "report_settings" in changes:
        preferences = changes.pop("report_settings")
        if "page_margins" in preferences:
            preferences["page_margins"] = {
                **profile.report_settings.get("page_margins", {}),
                **preferences["page_margins"],
            }
        profile.report_settings = {**profile.report_settings, **preferences}
    for key, value in changes.items():
        setattr(profile, key, value)
    db.commit()
    if "avatar_url" in changes:
        _remove_previous(previous)
    return _response(user, profile)


def _remove_previous(url: str | None):
    if url and url.startswith("/storage/avatars/"):
        (Path(settings.storage_dir) / "avatars" / Path(url).name).unlink(missing_ok=True)


@router.post("/avatar")
def upload_avatar(
    file: UploadFile, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> ProfileResponse:
    limit = 5 * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "Размер фото не должен превышать 5 МБ.")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > 25_000_000:
                raise HTTPException(413, "Выберите фото до 25 мегапикселей.")
            source.thumbnail((512, 512))
            image = ImageOps.exif_transpose(source).convert("RGBA")
            avatar = Image.new("RGB", image.size, "white")
            avatar.paste(image, mask=image.getchannel("A"))
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Выберите исправный файл JPEG, PNG или WebP.") from exc

    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    profile = db.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id, report_settings={})
        db.add(profile)
    previous = profile.avatar_url
    directory = Path(settings.storage_dir) / "avatars"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid4().hex}.jpg"
    try:
        avatar.save(path, quality=90)
        profile.avatar_url = f"/storage/avatars/{path.name}"
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    _remove_previous(previous)
    return _response(user, profile)
