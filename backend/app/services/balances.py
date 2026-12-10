from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models.models import Expense, Group, GroupMember, User
from app.schemas.expenses import GroupBalancesOut, MemberBalanceOut, TransferOut

def compute_group_balances(db: Session, group_id: int) -> GroupBalancesOut:
    group = db.get(Group, group_id)
    if group is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Groupe introuvable.",
        )
    # 1. Récupérer les membres du groupe
    member_rows = db.execute(
        select(GroupMember.user_id, User.name)
        .join(User, User.id == GroupMember.user_id)
        .where(GroupMember.group_id == group_id)
    ).all()

    names: dict[int, str] = {r.user_id: r.name for r in member_rows}
    net: dict[int, int] = {r.user_id: 0 for r in member_rows}

    # 2. Ajouter ce que chacun a payé et retirer sa part due
    expenses = db.scalars(
        select(Expense)
        .options(selectinload(Expense.splits), selectinload(Expense.aids))
        .where(Expense.group_id == group_id)
    ).all()

    for exp in expenses:
        aid_total = sum(aid.amount_cents for aid in exp.aids)
        if exp.paid_by in net:
            net[exp.paid_by] += exp.amount_cents - aid_total
        for aid in exp.aids:
            if aid.helper_id in net:
                net[aid.helper_id] += aid.amount_cents
        for split in exp.splits:
            if split.user_id in net:
                net[split.user_id] -= split.share_cents

    balances = [
        MemberBalanceOut(user_id=uid, name=names[uid], net_cents=amount)
        for uid, amount in net.items()
    ]

    # 3. Calculer les remboursements simplifiés (débiteurs -> créditeurs)
    transfers: list[TransferOut] = []
    # A recorded aid is a required direct repayment from beneficiary to helper.
    # Its funding is already included in the expense's payment total above.
    for exp in expenses:
        for aid in exp.aids:
            if aid.beneficiary_id not in net or aid.helper_id not in net:
                continue
            amount = aid.amount_cents
            net[aid.beneficiary_id] += amount
            net[aid.helper_id] -= amount
            transfers.append(TransferOut(
                from_user_id=aid.beneficiary_id, from_name=names[aid.beneficiary_id],
                to_user_id=aid.helper_id, to_name=names[aid.helper_id], amount_cents=amount,
                is_aid_repayment=True,
            ))

    # Remaining balances settle the remaining expense obligations.
    debtors = sorted([[uid, -amt] for uid, amt in net.items() if amt < 0], key=lambda x: x[1], reverse=True)
    creditors = sorted([[uid, amt] for uid, amt in net.items() if amt > 0], key=lambda x: x[1], reverse=True)
    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        d_id, d_owe = debtors[i]
        c_id, c_owed = creditors[j]
        pay = min(d_owe, c_owed)

        transfers.append(
            TransferOut(
                from_user_id=d_id,
                from_name=names[d_id],
                to_user_id=c_id,
                to_name=names[c_id],
                amount_cents=pay,
            )
        )

        debtors[i][1] -= pay
        creditors[j][1] -= pay
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1

    return GroupBalancesOut(
        group_id=group_id,
        currency=group.currency,
        balances=balances,
        transfers=transfers,
    )
