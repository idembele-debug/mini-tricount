from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

class GroupCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Le nom du groupe doit contenir au moins 2 caractères.")
        return v

class GroupJoin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invite_code: str = Field(min_length=4, max_length=32)

class GroupMemberOut(BaseModel):
    user_id: int
    name: str
    role: str
    
class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    invite_code: str
    created_by: int
    created_at: datetime

class GroupDetailOut(GroupOut):
    members: list[GroupMemberOut]