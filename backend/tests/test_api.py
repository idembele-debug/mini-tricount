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
    assert set(first.json()) == {"id", "email", "name", "created_at"}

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
        {"user_id": user_id, "name": "Amadou", "role": "admin"}
    ]

    listed = client.get("/groups", headers=auth_header(token))
    assert listed.status_code == 200
    assert listed.json()[0]["currency"] == "EUR"


def test_group_currency_defaults_to_mad_and_rejects_unknown_codes(client):
    _, token = register_and_login(client, "amadou@test.com", "Amadou")
    created = client.post("/groups", json={"name": "Coloc"}, headers=auth_header(token))
    assert created.status_code == 201
    assert created.json()["currency"] == "MAD"

    rejected = client.post(
        "/groups",
        json={"name": "Crypto", "currency": "BTC"},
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
            "paid_by": user_id,
            "splits": [{"user_id": user_id, "share_cents": 300}],
        },
        headers=auth_header(token),
    )
    assert created.status_code == 201

    listed = client.get(f"/groups/{group_id}/expenses", headers=auth_header(token))
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["title"] == "Pain"
    assert listed.json()[0]["paid_by"] == user_id
    assert listed.json()[0]["amount_cents"] == 300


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
            "paid_by": amadou_id,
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
    assert nets == {amadou_id: 200, issa_id: -100, lina_id: -100}
    transfers = {(item["from_user_id"], item["to_user_id"], item["amount_cents"]) for item in body["transfers"]}
    assert transfers == {(issa_id, amadou_id, 100), (lina_id, amadou_id, 100)}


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
            "paid_by": user_id,
            "splits": [{"user_id": user_id, "share_cents": 400}],
        },
        headers=auth_header(token),
    )
    assert mismatch.status_code == 422

    created = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Marché",
            "amount_cents": 1000,
            "paid_by": user_id,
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
            "paid_by": admin_id,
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
            "paid_by": member_id,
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

    _, token = register_and_login(client, "routes@test.com", "Routes")
    unknown_id = client.get("/groups/pas-un-id", headers=auth_header(token))
    assert unknown_id.status_code == 422


def test_expense_rejects_duplicate_splits_and_outside_payer(client):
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
            "paid_by": user_id,
            "splits": [
                {"user_id": user_id, "share_cents": 400},
                {"user_id": user_id, "share_cents": 600},
            ],
        },
        headers=auth_header(token),
    )
    assert duplicated.status_code == 422

    outside_payer = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Externe",
            "amount_cents": 1000,
            "paid_by": outsider_id,
            "splits": [{"user_id": user_id, "share_cents": 1000}],
        },
        headers=auth_header(token),
    )
    assert outside_payer.status_code == 400

    balances = client.get(f"/groups/{group_id}/balances", headers=auth_header(token))
    assert balances.status_code == 200
    assert balances.json()["currency"] == "USD"
    assert balances.json()["transfers"] == []
