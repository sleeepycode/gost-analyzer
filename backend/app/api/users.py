from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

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
    return _response(user, profile)
