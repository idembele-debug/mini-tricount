from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
import base64
import binascii
import re


class UserRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=2, max_length=100)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Adresse email invalide.")
        return v

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Le nom doit contenir au moins 2 caractères.")
        return v


class UserLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    avatar_data: str | None = Field(default=None, max_length=14_000_000)
    profile_color: str | None = Field(default=None, max_length=7)

    @field_validator("avatar_data")
    @classmethod
    def validate_avatar_data(cls, value: str | None) -> str | None:
        if value is None:
            return None
        match = re.fullmatch(r"data:(image/(?:jpeg|png|gif|webp));base64,([A-Za-z0-9+/]+={0,2})", value)
        if match is None:
            raise ValueError("La photo doit être une image JPEG, PNG, GIF ou WebP valide.")
        mime_type, encoded = match.groups()
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("Le contenu de la photo est invalide.")
        if not raw or len(raw) > 10 * 1024 * 1024:
            raise ValueError("La photo ne doit pas dépasser 10 Mio.")
        signatures = {
            "image/jpeg": raw.startswith(b"\xff\xd8\xff"),
            "image/png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/gif": raw.startswith((b"GIF87a", b"GIF89a")),
            "image/webp": len(raw) >= 12 and raw.startswith(b"RIFF") and raw[8:12] == b"WEBP",
        }
        if not signatures[mime_type]:
            raise ValueError("Le type de la photo ne correspond pas à son contenu.")
        return value

    @field_validator("profile_color")
    @classmethod
    def validate_profile_color(cls, value: str | None) -> str | None:
        if value is None or re.fullmatch(r"#[0-9a-fA-F]{6}", value) is None:
            raise ValueError("La couleur doit être au format hexadécimal #RRGGBB.")
        return value.lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    avatar_data: str | None = None
    profile_color: str | None = None
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
