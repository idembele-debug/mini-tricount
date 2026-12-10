from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from app.api.deps import get_current_user, verify_group_member
from app.core.database import get_db
from app.models.models import Expense, ExpenseAid, ExpenseSplit, GroupMember, User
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

    if payload.paid_by not in member_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le payeur doit être membre du groupe.",
        )

    for split in payload.splits:
        if split.user_id not in member_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"L'utilisateur {split.user_id} n'est pas membre de ce groupe.",
            )

    shares = {split.user_id: split.share_cents for split in payload.splits}
    aided_by_beneficiary: dict[int, int] = {}
    for aid in payload.aids:
        if aid.helper_id not in member_ids or aid.beneficiary_id not in member_ids:
            raise HTTPException(status_code=400, detail="L’aidant et le bénéficiaire doivent être membres du groupe.")
        if aid.helper_id == aid.beneficiary_id:
            raise HTTPException(status_code=400, detail="Un membre ne peut pas s’aider lui-même.")
        if aid.beneficiary_id not in shares:
            raise HTTPException(status_code=400, detail="Le bénéficiaire doit participer à la dépense.")
        aided_by_beneficiary[aid.beneficiary_id] = aided_by_beneficiary.get(aid.beneficiary_id, 0) + aid.amount_cents
    if any(amount > shares[user_id] for user_id, amount in aided_by_beneficiary.items()):
        raise HTTPException(status_code=400, detail="Le total des aides ne peut pas dépasser la part due du bénéficiaire.")
    if sum(aided_by_beneficiary.values()) > payload.amount_cents:
        raise HTTPException(status_code=400, detail="Le total des aides dépasse le montant de la dépense.")

    expense = Expense(
        group_id=group_id,
        created_by=current_user.id,
        paid_by=payload.paid_by,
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
        .options(selectinload(Expense.splits), selectinload(Expense.aids))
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
        .options(selectinload(Expense.splits), selectinload(Expense.aids))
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
