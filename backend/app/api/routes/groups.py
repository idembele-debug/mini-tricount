import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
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

@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = Group(
        name=payload.name,
        invite_code=secrets.token_urlsafe(8), # Génère un code d'invitation unique grace a secrets.token_urlsafe(8)
        created_by=current_user.id,
    )
    db.add(group)
    db.flush()  # Récupère group.id sans encore valider la transaction

    member = GroupMember(
        group_id=group.id,
        user_id=current_user.id,
        role="admin",
    )
    db.add(member)
    db.commit()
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

@router.post("/join", response_model=GroupOut)
def join_group(
    payload: GroupJoin,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    group = db.scalar(select(Group).where(Group.invite_code == payload.invite_code.strip()))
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
    db.commit()
    return group

@router.get("/{group_id}", response_model=GroupDetailOut)
def get_group_detail(
    group_id: int,
    membership: GroupMember = Depends(verify_group_member),
    db: Session = Depends(get_db),
):
    group = db.get(Group, group_id)
    rows = db.execute(
        select(GroupMember.user_id, User.name, GroupMember.role)
        .join(User, User.id == GroupMember.user_id)
        .where(GroupMember.group_id == group_id)
    ).all()

    return GroupDetailOut(
        id=group.id,
        name=group.name,
        invite_code=group.invite_code,
        created_by=group.created_by,
        created_at=group.created_at,
        members=[GroupMemberOut(user_id=r.user_id, name=r.name, role=r.role) for r in rows],
    )