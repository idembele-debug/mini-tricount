from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from app.api.deps import get_current_user, verify_group_member
from app.core.database import get_db
from app.models.models import Expense, ExpenseAid, ExpenseContribution, ExpenseSplit, GroupMember, User
from app.schemas.expenses import ExpenseCreate, ExpenseOut, GroupBalancesOut
from app.services.balances import compute_group_balances

router = APIRouter(prefix="/groups/{group_id}", tags=["Dépenses et Soldes"])

@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    group_id: int,
    payload: ExpenseCreate,
    membership: GroupMember = Depends(verify_group_member),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member_ids = set(
        db.scalars(
            select(GroupMember.user_id).where(GroupMember.group_id == group_id)
        ).all()
    )

    for split in payload.splits:
        if split.user_id not in member_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"L'utilisateur {split.user_id} n'est pas membre de ce groupe.",
            )

    shares = {split.user_id: split.share_cents for split in payload.splits}
    contributions = {item.user_id: item.amount_cents for item in payload.contributions}
    if payload.contributions:
        if set(contributions) != set(shares):
            raise HTTPException(status_code=400, detail="Chaque participant doit avoir un montant mis.")
        if sum(contributions.values()) < payload.amount_cents:
            raise HTTPException(status_code=400, detail="Le total des montants mis doit couvrir la dépense.")
        if sum(shares.values()) != payload.amount_cents:
            raise HTTPException(status_code=400, detail="La somme des parts fixes doit correspondre au montant total.")
    elif sum(shares.values()) != payload.amount_cents:
        raise HTTPException(status_code=400, detail="La somme des parts doit être exactement égale au montant total.")
    aided_by_beneficiary: dict[int, int] = {}
    for aid in payload.aids:
        if aid.helper_id not in member_ids or aid.beneficiary_id not in member_ids:
            raise HTTPException(status_code=400, detail="L’aidant et le bénéficiaire doivent être membres du groupe.")
        if aid.helper_id == aid.beneficiary_id:
            raise HTTPException(status_code=400, detail="Un membre ne peut pas s’aider lui-même.")
        if aid.beneficiary_id not in shares:
            raise HTTPException(status_code=400, detail="Le bénéficiaire doit participer à la dépense.")
        if payload.contributions and aid.helper_id not in shares:
            raise HTTPException(status_code=400, detail="L'aidant doit participer à la dépense.")
        aided_by_beneficiary[aid.beneficiary_id] = aided_by_beneficiary.get(aid.beneficiary_id, 0) + aid.amount_cents
    if payload.contributions:
        surplus = {uid: contributions[uid] - shares[uid] for uid in shares}
        if any(amount > max(0, -surplus[uid]) for uid, amount in aided_by_beneficiary.items()):
            raise HTTPException(status_code=400, detail="L'aide dépasse le manque du bénéficiaire.")
        helped_by_member: dict[int, int] = {}
        for aid in payload.aids:
            helped_by_member[aid.helper_id] = helped_by_member.get(aid.helper_id, 0) + aid.amount_cents
        if any(amount > max(0, surplus[uid]) for uid, amount in helped_by_member.items()):
            raise HTTPException(status_code=400, detail="L'aide dépasse le surplus disponible de l'aidant.")
    elif any(amount > shares[user_id] for user_id, amount in aided_by_beneficiary.items()):
        raise HTTPException(status_code=400, detail="Le total des aides ne peut pas dépasser la part due du bénéficiaire.")

    expense = Expense(
        group_id=group_id,
        created_by=current_user.id,
        title=payload.title,
        amount_cents=payload.amount_cents,
    )
    db.add(expense)
    db.flush()

    for split in payload.splits:
        db.add(
            ExpenseSplit(
                expense_id=expense.id,
                user_id=split.user_id,
                share_cents=split.share_cents,
            )
        )

    for aid in payload.aids:
        db.add(ExpenseAid(expense_id=expense.id, helper_id=aid.helper_id,
                          beneficiary_id=aid.beneficiary_id, amount_cents=aid.amount_cents))
    for contribution in payload.contributions:
        db.add(ExpenseContribution(expense_id=expense.id, user_id=contribution.user_id,
                                   amount_cents=contribution.amount_cents))

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La dépense ne respecte pas les contraintes du groupe.",
        )

    created = db.scalar(
        select(Expense)
        .options(selectinload(Expense.splits), selectinload(Expense.aids), selectinload(Expense.contributions))
        .where(Expense.id == expense.id)
    )
    if created is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Une erreur interne est survenue.",
        )
    return created

@router.get("/expenses", response_model=list[ExpenseOut])
def list_expenses(
    group_id: int,
    membership: GroupMember = Depends(verify_group_member),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Expense)
        .options(selectinload(Expense.splits), selectinload(Expense.aids), selectinload(Expense.contributions))
        .where(Expense.group_id == group_id)
        .order_by(Expense.created_at.desc())
    )
    return list(db.scalars(stmt).all())

@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    group_id: int,
    expense_id: int,
    membership: GroupMember = Depends(verify_group_member),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    expense = db.scalar(
        select(Expense).where(Expense.id == expense_id, Expense.group_id == group_id)
    )
    if expense is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dépense introuvable dans ce groupe.",
        )

    if expense.created_by != current_user.id and membership.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seul le créateur de la dépense ou l'admin du groupe peut la supprimer.",
        )

    db.delete(expense)
    db.commit()

@router.get("/balances", response_model=GroupBalancesOut, response_model_exclude_defaults=True)
def get_group_balances(
    group_id: int,
    membership: GroupMember = Depends(verify_group_member),
    db: Session = Depends(get_db),
):
    return compute_group_balances(db, group_id)
