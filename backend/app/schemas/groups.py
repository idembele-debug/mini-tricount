from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_CURRENCIES = frozenset({"MAD", "EUR", "USD", "XOF"})


class GroupCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    currency: str = Field(default="MAD", min_length=3, max_length=3)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Le nom du groupe doit contenir au moins 2 caractères.")
        return value

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        code = value.strip().upper()
        if code not in ALLOWED_CURRENCIES:
            raise ValueError(
                "Devise non prise en charge. Utilisez MAD, EUR, USD ou XOF."
            )
        return code


class GroupJoin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invite_code: str = Field(min_length=4, max_length=32)

    @field_validator("invite_code", mode="before")
    @classmethod
    def clean_invite_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class GroupMemberOut(BaseModel):
    user_id: int
    name: str
    avatar_data: str | None = None
    role: str


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    invite_code: str
    currency: str
    created_by: int
    created_at: datetime
    joined_at: datetime | None = None


class GroupDetailOut(GroupOut):
    members: list[GroupMemberOut]
