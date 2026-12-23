from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class ProfileData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)


Margin = Annotated[int, Field(strict=True, ge=10, le=40)]


class PageMargins(ProfileData):
    """Поля в миллиметрах, как в редакторе."""

    top: Margin = 20
    right: Margin = 15
    bottom: Margin = 20
    left: Margin = 30


class ReportSettings(ProfileData):
    name_format: Literal["full", "initials"] = "full"
    work_type: Literal["laboratory", "practical", "coursework"] = "laboratory"
    font_family: Literal["Times New Roman", "Arial", "Calibri"] = "Times New Roman"
    font_size_pt: Literal[10, 12, 14, 16, 18, 20, 24] = 14
    line_spacing: float = Field(default=1.5, ge=1, le=3, strict=True)
    first_line_indent_cm: float = Field(default=1.25, ge=0, le=5, strict=True)
    page_margins: PageMargins = Field(default_factory=PageMargins)
    title_page: bool = Field(default=True, strict=True)
    table_of_contents: bool = Field(default=False, strict=True)


AvatarPath = Annotated[str, Field(pattern=r"^/storage/avatars/[a-f0-9]{32}\.jpg$")]


class ProfileFields(ProfileData):
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    avatar_url: HttpUrl | AvatarPath | None = None
    university: str | None = Field(default=None, max_length=500)
    faculty: str | None = Field(default=None, max_length=255)
    department: str | None = Field(default=None, max_length=255)
    study_program: str | None = Field(default=None, max_length=255)
    course: int | None = Field(default=None, ge=1, le=8, strict=True)
    student_group: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=120)
    report_settings: ReportSettings = Field(default_factory=ReportSettings)


class ProfileUpdate(ProfileFields):
    avatar_url: HttpUrl | None = None
    display_name: str | None = Field(default=None, max_length=120)

    @field_validator("*", mode="before")
    @classmethod
    def clear_blank_strings(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ProfileResponse(ProfileFields):
    user_id: str
    email: str
    display_name: str | None
