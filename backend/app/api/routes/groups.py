import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, verify_group_member
from app.core.database import get_db
from app.models.models import Group, GroupMember, User
from app.schemas.groups import (
    GroupCreate,
    GroupDetailOut,
    GroupJoin,
    GroupMemberOut,
    GroupOut,
)

router = APIRouter(prefix="/groups", tags=["Groupes"])


def _generate_invite_code(db: Session) -> str:
    for _ in range(5):
        code = secrets.token_urlsafe(8)
        exists = db.scalar(select(Group.id).where(Group.invite_code == code))
        if exists is None:
            return code
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Impossible de générer un code d'invitation.",
    )


def _commit_or_conflict(db: Session, detail: str) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = Group(
        name=payload.name,
        invite_code=_generate_invite_code(db),
        currency=payload.currency,
        created_by=current_user.id,
    )
    db.add(group)
    db.flush()

    db.add(
        GroupMember(
            group_id=group.id,
            user_id=current_user.id,
            role="admin",
        )
    )
    _commit_or_conflict(db, "Impossible de créer le groupe.")
    db.refresh(group)
    return group


@router.get("", response_model=list[GroupOut])
def list_my_groups(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == current_user.id)
        .order_by(Group.created_at.desc())
    )
    return list(db.scalars(stmt).all())


# Avant /{group_id} : sinon le segment "join" serait interprété comme un identifiant.
@router.post("/join", response_model=GroupOut)
def join_group(
    payload: GroupJoin,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = db.scalar(select(Group).where(Group.invite_code == payload.invite_code))
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Code d'invitation invalide.",
        )

    existing = db.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group.id,
            GroupMember.user_id == current_user.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vous êtes déjà membre de ce groupe.",
        )

    db.add(GroupMember(group_id=group.id, user_id=current_user.id, role="member"))
    _commit_or_conflict(db, "Vous êtes déjà membre de ce groupe.")
    return group


@router.get("/{group_id}", response_model=GroupDetailOut)
def get_group_detail(
    group_id: int,
    membership: GroupMember = Depends(verify_group_member),
    db: Session = Depends(get_db),
):
    group = db.get(Group, group_id)
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Groupe introuvable.",
        )

    rows = db.execute(
        select(GroupMember.user_id, User.name, GroupMember.role)
        .join(User, User.id == GroupMember.user_id)
        .where(GroupMember.group_id == group_id)
        .order_by(GroupMember.joined_at.asc())
    ).all()

    return GroupDetailOut(
        id=group.id,
        name=group.name,
        invite_code=group.invite_code,
        currency=group.currency,
        created_by=group.created_by,
        created_at=group.created_at,
        members=[
            GroupMemberOut(user_id=row.user_id, name=row.name, role=row.role)
            for row in rows
        ],
    )
