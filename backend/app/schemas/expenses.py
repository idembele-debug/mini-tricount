from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class SplitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(gt=0)
    share_cents: int = Field(gt=0, le=100_000_000)

class ExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=150)
    amount_cents: int = Field(gt=0, le=100_000_000)
    paid_by: int = Field(gt=0)
    splits: list[SplitIn] = Field(min_length=1)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Le titre doit contenir au moins 2 caractères.")
        return v

    @model_validator(mode="after")
    def validate_splits(self) -> "ExpenseCreate":
        user_ids = [s.user_id for s in self.splits]
        if len(user_ids) != len(set(user_ids)):
            raise ValueError("Un participant ne peut pas apparaître deux fois dans les parts.")
        if sum(s.share_cents for s in self.splits) != self.amount_cents:
            raise ValueError("La somme des parts doit être exactement égale au montant total.")
        return self

class SplitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: int
    share_cents: int

class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    group_id: int
    created_by: int
    paid_by: int
    title: str
    amount_cents: int
    created_at: datetime
    splits: list[SplitOut]

class MemberBalanceOut(BaseModel):
    user_id: int
    name: str
    net_cents: int  # Positif = on lui doit de l'argent ; Négatif = il doit de l'argent

class TransferOut(BaseModel):
    from_user_id: int
    from_name: str
    to_user_id: int
    to_name: str
    amount_cents: int

class GroupBalancesOut(BaseModel):
    group_id: int
    currency: str
    balances: list[MemberBalanceOut]
    transfers: list[TransferOut]