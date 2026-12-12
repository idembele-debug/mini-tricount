import base64

from tests.helpers import auth_header, register_and_login


def test_health(client):
    response = client.get("/health")
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"


def test_register_duplicate_email_returns_409(client):
    payload = {"email": "Amadou@test.com", "name": "Amadou", "password": "MotDePasseSolide123!"}
    first = client.post("/auth/register", json=payload)
    assert first.status_code == 201
    assert first.json()["email"] == "amadou@test.com"
    assert set(first.json()) == {"id", "email", "name", "created_at", "avatar_data", "profile_color"}

    second = client.post("/auth/register", json=payload)
    assert second.status_code == 409


def test_group_currency_is_stored_and_returned(client):
    user_id, token = register_and_login(client, "amadou@test.com", "Amadou")
    created = client.post(
        "/groups",
        json={"name": "  Voyage  ", "currency": "eur"},
        headers=auth_header(token),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Voyage"
    assert body["currency"] == "EUR"
    assert body["created_by"] == user_id

    detail = client.get(f"/groups/{body['id']}", headers=auth_header(token))
    assert detail.status_code == 200
    assert detail.json()["currency"] == "EUR"
    assert detail.json()["members"] == [
        {"user_id": user_id, "name": "Amadou", "avatar_data": None, "role": "admin"}
    ]

    listed = client.get("/groups", headers=auth_header(token))
    assert listed.status_code == 200
    assert listed.json()[0]["currency"] == "EUR"


def test_group_currency_supports_only_mad_eur_usd_xof(client):
    user_id, token = register_and_login(client, "amadou@test.com", "Amadou")
    created = client.post("/groups", json={"name": "Coloc"}, headers=auth_header(token))
    assert created.status_code == 201
    assert created.json()["currency"] == "MAD"

    xof_group_id = None
    for currency in ("MAD", "EUR", "USD", "XOF"):
        accepted = client.post(
            "/groups",
            json={"name": f"Groupe {currency}", "currency": currency.lower()},
            headers=auth_header(token),
        )
        assert accepted.status_code == 201
        assert accepted.json()["currency"] == currency
        group_id = accepted.json()["id"]
        expense = client.post(
            f"/groups/{group_id}/expenses",
            json={"title": "Repas", "amount_cents": 300,
                  "splits": [{"user_id": user_id, "share_cents": 300}]},
            headers=auth_header(token),
        )
        assert expense.status_code == 201
        assert client.get(f"/groups/{group_id}/balances", headers=auth_header(token)).json()["currency"] == currency
        if currency == "XOF":
            xof_group_id = accepted.json()["id"]

    assert xof_group_id is not None
    assert client.get(f"/groups/{xof_group_id}", headers=auth_header(token)).json()["currency"] == "XOF"
    assert client.get(f"/groups/{xof_group_id}/balances", headers=auth_header(token)).json()["currency"] == "XOF"

    for currency in ("GBP", "CHF", "CAD", "BTC"):
        rejected = client.post(
            "/groups",
            json={"name": f"Refus {currency}", "currency": currency},
            headers=auth_header(token),
        )
        assert rejected.status_code == 422

    extra = client.post(
        "/groups",
        json={"name": "Test", "currency": "EUR", "role": "admin"},
        headers=auth_header(token),
    )
    assert extra.status_code == 422


def test_join_group_trims_code_and_blocks_duplicates(client):
    _, owner = register_and_login(client, "amadou@test.com", "Amadou")
    _, guest = register_and_login(client, "issa@test.com", "Issa")
    created = client.post("/groups", json={"name": "Resto", "currency": "MAD"}, headers=auth_header(owner))
    code = created.json()["invite_code"]
    group_id = created.json()["id"]

    unknown = client.post("/groups/join", json={"invite_code": "code-inconnu"}, headers=auth_header(guest))
    assert unknown.status_code == 404

    joined = client.post(
        "/groups/join",
        json={"invite_code": f"  {code}  "},
        headers=auth_header(guest),
    )
    assert joined.status_code == 200
    assert joined.json()["id"] == group_id

    again = client.post("/groups/join", json={"invite_code": code}, headers=auth_header(guest))
    assert again.status_code == 409

    guest_groups = client.get("/groups", headers=auth_header(guest))
    assert [group["id"] for group in guest_groups.json()] == [group_id]


def test_group_member_can_leave_admin_can_remove_and_other_member_is_forbidden(client):
    _, admin_token = register_and_login(client, "group-admin@test.com", "Admin")
    member_id, member_token = register_and_login(client, "group-member@test.com", "Membre")
    target_id, _ = register_and_login(client, "group-target@test.com", "Cible")
    created = client.post("/groups", json={"name": "Équipe"}, headers=auth_header(admin_token)).json()
    group_id = created["id"]
    for token in (member_token, client.post("/auth/login", json={
        "email": "group-target@test.com", "password": "MotDePasseSolide123!",
    }).json()["access_token"]):
        assert client.post("/groups/join", json={"invite_code": created["invite_code"]}, headers=auth_header(token)).status_code == 200

    forbidden = client.delete(
        f"/groups/{group_id}/members/{target_id}", headers=auth_header(member_token)
    )
    assert forbidden.status_code == 403

    self_leave = client.delete(
        f"/groups/{group_id}/members/{member_id}", headers=auth_header(member_token)
    )
    assert self_leave.status_code == 204
    assert client.get(f"/groups/{group_id}", headers=auth_header(member_token)).status_code == 403

    admin_remove = client.delete(
        f"/groups/{group_id}/members/{target_id}", headers=auth_header(admin_token)
    )
    assert admin_remove.status_code == 204
    detail = client.get(f"/groups/{group_id}", headers=auth_header(admin_token)).json()
    assert [person["user_id"] for person in detail["members"]] == [created["created_by"]]


def test_member_cannot_leave_with_open_balance_and_solo_group_admin_cannot_leave(client):
    owner_id, owner_token = register_and_login(client, "group-owner@test.com", "Owner")
    member_id, member_token = register_and_login(client, "group-debtor@test.com", "Débiteur")
    created = client.post("/groups", json={"name": "Décompte"}, headers=auth_header(owner_token)).json()
    group_id = created["id"]
    assert client.post("/groups/join", json={"invite_code": created["invite_code"]}, headers=auth_header(member_token)).status_code == 200
    expense = client.post(f"/groups/{group_id}/expenses", headers=auth_header(owner_token), json={
        "title": "Avance", "amount_cents": 10000,
        "splits": [{"user_id": owner_id, "share_cents": 5000}, {"user_id": member_id, "share_cents": 5000}],
        "contributions": [{"user_id": owner_id, "amount_cents": 7000}, {"user_id": member_id, "amount_cents": 3000}],
    })
    assert expense.status_code == 201
    open_balance = client.delete(f"/groups/{group_id}/members/{member_id}", headers=auth_header(member_token))
    assert open_balance.status_code == 409
    last_admin = client.delete(f"/groups/{group_id}/members/{owner_id}", headers=auth_header(owner_token))
    assert last_admin.status_code == 409


def test_last_admin_can_leave_when_another_member_is_promoted(client):
    owner_id, owner_token = register_and_login(client, "departing-admin@test.com", "Admin sortant")
    member_id, member_token = register_and_login(client, "promoted-member@test.com", "Futur admin")
    created = client.post("/groups", json={"name": "Relais"}, headers=auth_header(owner_token)).json()
    group_id = created["id"]
    assert client.post("/groups/join", json={"invite_code": created["invite_code"]}, headers=auth_header(member_token)).status_code == 200

    left = client.delete(f"/groups/{group_id}/members/{owner_id}", headers=auth_header(owner_token))
    assert left.status_code == 204
    detail = client.get(f"/groups/{group_id}", headers=auth_header(member_token)).json()
    assert detail["members"] == [{"user_id": member_id, "name": "Futur admin", "avatar_data": None, "role": "admin"}]


def test_me_lists_expenses_and_rejects_a_weak_password(client):
    weak = client.post(
        "/auth/register",
        json={"email": "faible@test.com", "name": "Faible", "password": "court"},
    )
    assert weak.status_code == 422

    user_id, token = register_and_login(client, "amadou@test.com", "Amadou")
    me = client.get("/auth/me", headers=auth_header(token))
    assert me.status_code == 200
    assert me.json()["id"] == user_id
    assert me.json()["email"] == "amadou@test.com"
    assert "password" not in me.json()
    assert "password_hash" not in me.json()
    assert client.get("/auth/me").status_code == 401

    group_id = client.post(
        "/groups",
        json={"name": "Courses", "currency": "EUR"},
        headers=auth_header(token),
    ).json()["id"]
    created = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Pain",
            "amount_cents": 300,
            "splits": [{"user_id": user_id, "share_cents": 300}],
        },
        headers=auth_header(token),
    )
    assert created.status_code == 201

    listed = client.get(f"/groups/{group_id}/expenses", headers=auth_header(token))
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["title"] == "Pain"
    assert listed.json()[0]["amount_cents"] == 300


def test_profile_can_be_updated_and_invalid_profile_values_are_rejected(client):
    _, token = register_and_login(client, "profile@test.com", "Profil")
    avatar = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aWcAAAAASUVORK5CYII="
    avatar_only = client.patch("/auth/me", headers=auth_header(token), json={"avatar_data": avatar})
    assert avatar_only.status_code == 200
    assert avatar_only.json()["avatar_data"] == avatar
    assert avatar_only.json()["profile_color"] is None

    banner_only = client.patch("/auth/me", headers=auth_header(token), json={"profile_color": "#ABCDEF"})
    assert banner_only.status_code == 200
    assert banner_only.json()["avatar_data"] == avatar
    assert banner_only.json()["profile_color"] == "#abcdef"

    both = client.patch("/auth/me", headers=auth_header(token), json={
        "avatar_data": avatar, "profile_color": "#123456",
    })
    assert both.status_code == 200
    assert both.json()["avatar_data"] == avatar
    assert both.json()["profile_color"] == "#123456"
    persisted = client.get("/auth/me", headers=auth_header(token))
    assert persisted.json()["avatar_data"] == avatar
    assert persisted.json()["profile_color"] == "#123456"
    assert client.patch("/auth/me", headers=auth_header(token), json={"avatar_data": "https://example.com/avatar.png"}).status_code == 422
    assert client.patch("/auth/me", headers=auth_header(token), json={"avatar_data": "data:image/png;base64,ZmFrZQ=="}).status_code == 422
    too_large = b"\x89PNG\r\n\x1a\n" + b"0" * (10 * 1024 * 1024)
    oversized_data = "data:image/png;base64," + base64.b64encode(too_large).decode("ascii")
    assert client.patch("/auth/me", headers=auth_header(token), json={"avatar_data": oversized_data}).status_code == 422
    assert client.patch("/auth/me", headers=auth_header(token), json={"profile_color": "red"}).status_code == 422


def test_authenticated_user_can_change_password(client):
    _, token = register_and_login(client, "password-change@test.com", "Compte")
    wrong = client.post("/auth/change-password", headers=auth_header(token), json={
        "current_password": "incorrect", "new_password": "AutreMotDePasse123!",
    })
    assert wrong.status_code == 400
    assert client.post("/auth/change-password", headers=auth_header(token), json={
        "current_password": "MotDePasseSolide123!", "new_password": "court",
    }).status_code == 422
    changed = client.post("/auth/change-password", headers=auth_header(token), json={
        "current_password": "MotDePasseSolide123!", "new_password": "AutreMotDePasse123!",
    })
    assert changed.status_code == 204
    assert client.post("/auth/login", json={
        "email": "password-change@test.com", "password": "MotDePasseSolide123!",
    }).status_code == 401
    assert client.post("/auth/login", json={
        "email": "password-change@test.com", "password": "AutreMotDePasse123!",
    }).status_code == 200


def test_member_can_leave_and_rejoin_group(client):
    owner_id, owner_token = register_and_login(client, "rejoin-owner@test.com", "Admin")
    member_id, member_token = register_and_login(client, "rejoin-member@test.com", "Membre")
    group = client.post("/groups", headers=auth_header(owner_token), json={"name": "Retrouvailles"}).json()
    assert client.post("/groups/join", headers=auth_header(member_token), json={"invite_code": group["invite_code"]}).status_code == 200
    joined_groups = client.get("/groups", headers=auth_header(member_token)).json()
    assert joined_groups[0]["joined_at"]
    assert client.delete(f"/groups/{group['id']}/members/{member_id}", headers=auth_header(member_token)).status_code == 204
    assert client.get("/groups", headers=auth_header(member_token)).json() == []
    rejoined = client.post("/groups/join", headers=auth_header(member_token), json={"invite_code": group["invite_code"]})
    assert rejoined.status_code == 200
    detail = client.get(f"/groups/{group['id']}", headers=auth_header(member_token)).json()
    assert {member["user_id"] for member in detail["members"]} == {owner_id, member_id}


def test_group_members_include_profile_avatar(client):
    owner_id, owner_token = register_and_login(client, "avatar-owner@test.com", "Admin")
    _, member_token = register_and_login(client, "avatar-member@test.com", "Membre")
    group = client.post("/groups", headers=auth_header(owner_token), json={"name": "Photos"}).json()
    avatar = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/aWcAAAAASUVORK5CYII="
    client.patch("/auth/me", headers=auth_header(member_token), json={"avatar_data": avatar})
    client.post("/groups/join", headers=auth_header(member_token), json={"invite_code": group["invite_code"]})
    members = client.get(f"/groups/{group['id']}", headers=auth_header(owner_token)).json()["members"]
    assert next(person for person in members if person["user_id"] != owner_id)["avatar_data"] == avatar


def test_profile_cors_preflight_allows_patch_and_authenticated_me(client):
    origin = "http://localhost:5173"
    preflight = client.options("/auth/me", headers={
        "Origin": origin,
        "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    assert "PATCH" in preflight.headers["access-control-allow-methods"]
    assert "authorization" in preflight.headers["access-control-allow-headers"].lower()

    _, token = register_and_login(client, "cors-profile@test.com", "Profil")
    me = client.get("/auth/me", headers={**auth_header(token), "Origin": origin})
    assert me.status_code == 200
    assert me.headers["access-control-allow-origin"] == origin

    updated = client.patch("/auth/me", headers={**auth_header(token), "Origin": origin}, json={
        "avatar_data": None, "profile_color": "#123456",
    })
    assert updated.status_code == 200
    assert updated.headers["access-control-allow-origin"] == origin


def test_shared_expense_proposes_transfers_in_group_currency(client):
    amadou_id, amadou_token = register_and_login(client, "amadou@test.com", "Amadou")
    issa_id, issa_token = register_and_login(client, "issa@test.com", "Issa")
    lina_id, lina_token = register_and_login(client, "lina@test.com", "Lina")

    created = client.post(
        "/groups",
        json={"name": "Maison", "currency": "eur"},
        headers=auth_header(amadou_token),
    )
    group_id = created.json()["id"]
    code = created.json()["invite_code"]
    assert client.post("/groups/join", json={"invite_code": code}, headers=auth_header(issa_token)).status_code == 200
    assert client.post("/groups/join", json={"invite_code": code}, headers=auth_header(lina_token)).status_code == 200

    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Courses",
            "amount_cents": 300,
            "splits": [
                {"user_id": amadou_id, "share_cents": 100},
                {"user_id": issa_id, "share_cents": 100},
                {"user_id": lina_id, "share_cents": 100},
            ],
        },
        headers=auth_header(amadou_token),
    )
    assert expense.status_code == 201

    balances = client.get(f"/groups/{group_id}/balances", headers=auth_header(issa_token))
    assert balances.status_code == 200
    body = balances.json()
    assert body["currency"] == "EUR"
    nets = {item["user_id"]: item["net_cents"] for item in body["balances"]}
    assert nets == {amadou_id: 0, issa_id: 0, lina_id: 0}
    assert body["transfers"] == []


def test_expense_aid_is_traced_and_settled_without_double_counting(client):
    amadou_id, amadou_token = register_and_login(client, "aid-amadou@test.com", "Amadou")
    issa_id, _ = register_and_login(client, "aid-issa@test.com", "Issa")
    lina_id, _ = register_and_login(client, "aid-lina@test.com", "Lina")
    group = client.post("/groups", json={"name": "Resto"}, headers=auth_header(amadou_token)).json()
    for email, name in [("aid-issa@test.com", "Issa"), ("aid-lina@test.com", "Lina")]:
        token = client.post("/auth/login", json={"email": email, "password": "MotDePasseSolide123!"}).json()["access_token"]
        assert client.post("/groups/join", json={"invite_code": group["invite_code"]}, headers=auth_header(token)).status_code == 200

    created = client.post(f"/groups/{group['id']}/expenses", headers=auth_header(amadou_token), json={
        "title": "Addition", "amount_cents": 39900,
        "splits": [
            {"user_id": amadou_id, "share_cents": 13300},
            {"user_id": issa_id, "share_cents": 13300},
            {"user_id": lina_id, "share_cents": 13300},
        ],
        "aids": [{"helper_id": lina_id, "beneficiary_id": issa_id, "amount_cents": 3300}],
        "contributions": [{"user_id": amadou_id, "amount_cents": 20000}, {"user_id": lina_id, "amount_cents": 17000}, {"user_id": issa_id, "amount_cents": 10000}],
    })
    assert created.status_code == 201
    assert created.json()["aids"] == [{"helper_id": lina_id, "beneficiary_id": issa_id, "amount_cents": 3300}]

    result = client.get(f"/groups/{group['id']}/balances", headers=auth_header(amadou_token)).json()
    nets = {row["user_id"]: row["net_cents"] for row in result["balances"]}
    assert nets == {amadou_id: 6700, issa_id: 0, lina_id: 400}
    assert result["transfers"] == [
        {"from_user_id": issa_id, "from_name": "Issa", "to_user_id": lina_id, "to_name": "Lina", "amount_cents": 3300, "is_aid_repayment": True},
    ]


def test_expense_aid_cannot_exceed_beneficiary_share_or_use_outsider(client):
    user_id, token = register_and_login(client, "aid-owner@test.com", "Owner")
    member_id, member_token = register_and_login(client, "aid-member@test.com", "Member")
    outsider_id, _ = register_and_login(client, "aid-outsider@test.com", "Outsider")
    group = client.post("/groups", json={"name": "Groupe"}, headers=auth_header(token)).json()
    client.post("/groups/join", json={"invite_code": group["invite_code"]}, headers=auth_header(member_token))
    base = {"title": "Test", "amount_cents": 100,
            "splits": [{"user_id": user_id, "share_cents": 50}, {"user_id": member_id, "share_cents": 50}]}
    over = client.post(f"/groups/{group['id']}/expenses", headers=auth_header(token), json={**base, "aids": [{"helper_id": user_id, "beneficiary_id": member_id, "amount_cents": 51}]})
    outsider = client.post(f"/groups/{group['id']}/expenses", headers=auth_header(token), json={**base, "aids": [{"helper_id": outsider_id, "beneficiary_id": member_id, "amount_cents": 10}]})
    assert over.status_code == 400
    assert outsider.status_code == 400


def test_one_cent_equal_split_is_exact_and_rejects_zero_cent_participant(client):
    user_id, token = register_and_login(client, "cents-owner@test.com", "Owner")
    member_id, member_token = register_and_login(client, "cents-member@test.com", "Member")
    group = client.post("/groups", json={"name": "Centimes"}, headers=auth_header(token)).json()
    client.post("/groups/join", json={"invite_code": group["invite_code"]}, headers=auth_header(member_token))
    rejected = client.post(f"/groups/{group['id']}/expenses", headers=auth_header(token), json={
        "title": "Un centime", "amount_cents": 1,
        "splits": [{"user_id": user_id, "share_cents": 1}, {"user_id": member_id, "share_cents": 0}],
    })
    accepted = client.post(f"/groups/{group['id']}/expenses", headers=auth_header(token), json={
        "title": "Un centime", "amount_cents": 1,
        "splits": [{"user_id": user_id, "share_cents": 1}],
    })
    assert rejected.status_code == 422
    assert accepted.status_code == 201
    assert sum(split["share_cents"] for split in accepted.json()["splits"]) == 1


def test_groups_require_authentication(client):
    assert client.get("/groups").status_code == 401
    assert client.post("/groups", json={"name": "Seul"}).status_code == 401


def test_expense_returns_splits_and_rejects_inconsistent_amounts(client):
    user_id, token = register_and_login(client, "amadou@test.com", "Amadou")
    group_id = client.post(
        "/groups",
        json={"name": "Courses"},
        headers=auth_header(token),
    ).json()["id"]

    mismatch = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Marché",
            "amount_cents": 1000,
            "splits": [{"user_id": user_id, "share_cents": 400}],
        },
        headers=auth_header(token),
    )
    assert mismatch.status_code == 400

    created = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Marché",
            "amount_cents": 1000,
            "splits": [{"user_id": user_id, "share_cents": 1000}],
        },
        headers=auth_header(token),
    )
    assert created.status_code == 201
    assert created.json()["splits"] == [{"user_id": user_id, "share_cents": 1000}]

    missing = client.delete(
        f"/groups/{group_id}/expenses/999999",
        headers=auth_header(token),
    )
    assert missing.status_code == 404


def test_admin_can_delete_a_member_expense_and_outsider_cannot_post(client):
    admin_id, admin_token = register_and_login(client, "amadou@test.com", "Amadou")
    member_id, member_token = register_and_login(client, "issa@test.com", "Issa")
    _, outsider_token = register_and_login(client, "intrus@test.com", "Intrus")

    created = client.post("/groups", json={"name": "Coloc"}, headers=auth_header(admin_token))
    group_id = created.json()["id"]
    client.post(
        "/groups/join",
        json={"invite_code": created.json()["invite_code"]},
        headers=auth_header(member_token),
    )

    blocked = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Intrusion",
            "amount_cents": 1000,
            "splits": [{"user_id": admin_id, "share_cents": 1000}],
        },
        headers=auth_header(outsider_token),
    )
    assert blocked.status_code == 403

    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Loyer",
            "amount_cents": 2000,
            "splits": [
                {"user_id": admin_id, "share_cents": 1000},
                {"user_id": member_id, "share_cents": 1000},
            ],
        },
        headers=auth_header(member_token),
    )
    assert expense.status_code == 201
    expense_id = expense.json()["id"]

    deleted = client.delete(
        f"/groups/{group_id}/expenses/{expense_id}",
        headers=auth_header(admin_token),
    )
    assert deleted.status_code == 204
    assert deleted.content == b""

    balances = client.get(f"/groups/{group_id}/balances", headers=auth_header(member_token))
    assert balances.status_code == 200
    assert balances.json()["transfers"] == []
    assert balances.json()["currency"] == "MAD"
    assert {item["net_cents"] for item in balances.json()["balances"]} == {0}


def test_openapi_exposes_the_contract(client):
    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]
    assert set(paths["/auth/register"]) >= {"post"}
    assert set(paths["/auth/login"]) >= {"post"}
    assert set(paths["/auth/me"]) >= {"get"}
    assert set(paths["/groups"]) >= {"get", "post"}
    assert set(paths["/groups/join"]) >= {"post"}
    assert "get" in paths["/groups/{group_id}"]
    assert set(paths["/groups/{group_id}/expenses"]) >= {"get", "post"}
    assert "delete" in paths["/groups/{group_id}/expenses/{expense_id}"]
    assert "get" in paths["/groups/{group_id}/balances"]
    assert "delete" in paths["/groups/{group_id}/members/{user_id}"]

    _, token = register_and_login(client, "routes@test.com", "Routes")
    unknown_id = client.get("/groups/pas-un-id", headers=auth_header(token))
    assert unknown_id.status_code == 422


def test_expense_rejects_duplicate_splits_and_outside_participant(client):
    user_id, token = register_and_login(client, "amadou@test.com", "Amadou")
    _, other_token = register_and_login(client, "issa@test.com", "Issa")
    group_id = client.post("/groups", json={"name": "Voyage", "currency": "USD"}, headers=auth_header(token)).json()["id"]
    other_group = client.post("/groups", json={"name": "Autre"}, headers=auth_header(other_token)).json()
    outsider_id = other_group["created_by"]

    duplicated = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Double",
            "amount_cents": 1000,
            "splits": [
                {"user_id": user_id, "share_cents": 400},
                {"user_id": user_id, "share_cents": 600},
            ],
        },
        headers=auth_header(token),
    )
    assert duplicated.status_code == 422

    outside_member = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Externe",
            "amount_cents": 1000,
            "splits": [{"user_id": outsider_id, "share_cents": 1000}],
        },
        headers=auth_header(token),
    )
    assert outside_member.status_code == 400

    balances = client.get(f"/groups/{group_id}/balances", headers=auth_header(token))
    assert balances.status_code == 200
    assert balances.json()["currency"] == "USD"
    assert balances.json()["transfers"] == []
