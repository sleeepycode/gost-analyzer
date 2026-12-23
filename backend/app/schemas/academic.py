from typing import Annotated

from pydantic import Field, field_validator

from app.schemas.user_profile import ProfileData


FullName = Annotated[str, Field(min_length=1, max_length=300)]
SubjectName = Annotated[str, Field(min_length=1, max_length=255)]
TeacherIds = Annotated[list[Annotated[str, Field(min_length=1, max_length=36)]], Field(max_length=100)]


class TeacherDetails(ProfileData):
    position: str | None = Field(default=None, max_length=150)
    department: str | None = Field(default=None, max_length=255)

    @field_validator("position", "department")
    @classmethod
    def clear_blank(cls, value):
        return value or None


class TeacherCreate(TeacherDetails):
    full_name: FullName


class TeacherUpdate(TeacherDetails):
    full_name: FullName | None = None

    @field_validator("full_name")
    @classmethod
    def require_name(cls, value):
        if value is None:
            raise ValueError("Full name cannot be null")
        return value


class TeacherResponse(TeacherCreate):
    id: str


class SubjectCreate(ProfileData):
    name: SubjectName
    teacher_ids: TeacherIds = Field(default_factory=list)


class SubjectUpdate(ProfileData):
    name: SubjectName | None = None
    teacher_ids: TeacherIds | None = None

    @field_validator("name", "teacher_ids")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Use an empty list to remove teachers. Name cannot be null.")
        return value


class SubjectResponse(SubjectCreate):
    id: str
