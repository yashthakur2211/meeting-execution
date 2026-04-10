"""Pydantic V2 schemas for user profile endpoints."""

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from app.common.enums import UserRole


class UpdateProfileRequest(BaseModel):
    """Fields the user can update on their own profile."""

    name: str | None = None
    email: EmailStr | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("Name must not be blank.")
        return v.strip() if v else v


class UpdateRoleRequest(BaseModel):
    """Organizer-only: change another user's role."""

    role: UserRole


class UserPublicResponse(BaseModel):
    """Minimal user info safe to expose to other users (e.g., in task assignee lists)."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    email: str
    role: UserRole
