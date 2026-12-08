import jwt

def register_and_login(client, email: str, name: str, password: str = "MotDePasseSolide123!") -> tuple[int, str]:
    reg = client.post("/auth/register", json={"email": email, "name": name, "password": password})
    assert reg.status_code == 201
    data = reg.json()
    assert "password_hash" not in data  # Jamais de fuite du hash

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return data["id"], login.json()["access_token"]

def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}

def test_amadou_issa_scenario_balances(client):
    amadou_id, amadou_token = register_and_login(client, "amadou@test.com", "Amadou")
    issa_id, issa_token = register_and_login(client, "issa@test.com", "Issa")

    # Amadou crée le groupe, Issa le rejoint via invite_code
    grp = client.post("/groups", json={"name": "Sortie Resto"}, headers=auth_header(amadou_token))
    assert grp.status_code == 201
    group_id = grp.json()["id"]
    invite_code = grp.json()["invite_code"]

    join = client.post("/groups/join", json={"invite_code": invite_code}, headers=auth_header(issa_token))
    assert join.status_code == 200

    # 1. Amadou paie sa part (150 -> 15000 centimes)
    r1 = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Resto part Amadou",
            "amount_cents": 15000,
            "paid_by": amadou_id,
            "splits": [{"user_id": amadou_id, "share_cents": 15000}],
        },
        headers=auth_header(amadou_token),
    )
    assert r1.status_code == 201

    # 2. Issa paie 75 (7500 centimes)
    r2 = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Resto part Issa",
            "amount_cents": 7500,
            "paid_by": issa_id,
            "splits": [{"user_id": issa_id, "share_cents": 7500}],
        },
        headers=auth_header(issa_token),
    )
    assert r2.status_code == 201

    # 3. Amadou avance 75 pour Issa
    r3 = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Avance pour Issa",
            "amount_cents": 7500,
            "paid_by": amadou_id,
            "splits": [{"user_id": issa_id, "share_cents": 7500}],
        },
        headers=auth_header(amadou_token),
    )
    assert r3.status_code == 201

    # Vérification des soldes calculés par le serveur
    bal = client.get(f"/groups/{group_id}/balances", headers=auth_header(issa_token))
    assert bal.status_code == 200
    body = bal.json()

    balances_by_id = {b["user_id"]: b["net_cents"] for b in body["balances"]}
    assert balances_by_id[amadou_id] == 7500
    assert balances_by_id[issa_id] == -7500
    assert body["transfers"] == [
        {
            "from_user_id": issa_id,
            "from_name": "Issa",
            "to_user_id": amadou_id,
            "to_name": "Amadou",
            "amount_cents": 7500,
        }
    ]

def test_owasp_a01_idor_group_access_blocked(client):
    _, amadou_token = register_and_login(client, "amadou@test.com", "Amadou")
    _, intrus_token = register_and_login(client, "intrus@test.com", "Intrus")

    grp = client.post("/groups", json={"name": "Privé"}, headers=auth_header(amadou_token))
    group_id = grp.json()["id"]

    # L'intrus tente d'accéder aux routes d'un groupe dont il n'est pas membre
    assert client.get(f"/groups/{group_id}", headers=auth_header(intrus_token)).status_code == 403
    assert client.get(f"/groups/{group_id}/expenses", headers=auth_header(intrus_token)).status_code == 403
    assert client.get(f"/groups/{group_id}/balances", headers=auth_header(intrus_token)).status_code == 403

def test_owasp_a01_member_cannot_delete_others_expense(client):
    amadou_id, amadou_token = register_and_login(client, "amadou@test.com", "Amadou")
    issa_id, issa_token = register_and_login(client, "issa@test.com", "Issa")

    grp = client.post("/groups", json={"name": "Coloc"}, headers=auth_header(amadou_token))
    group_id = grp.json()["id"]
    client.post("/groups/join", json={"invite_code": grp.json()["invite_code"]}, headers=auth_header(issa_token))

    exp = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Courses",
            "amount_cents": 10000,
            "paid_by": amadou_id,
            "splits": [{"user_id": amadou_id, "share_cents": 5000}, {"user_id": issa_id, "share_cents": 5000}],
        },
        headers=auth_header(amadou_token),
    )
    expense_id = exp.json()["id"]

    # Issa (simple member) ne peut pas supprimer la dépense créée par Amadou
    assert client.delete(f"/groups/{group_id}/expenses/{expense_id}", headers=auth_header(issa_token)).status_code == 403
    # Amadou (créateur) peut la supprimer
    assert client.delete(f"/groups/{group_id}/expenses/{expense_id}", headers=auth_header(amadou_token)).status_code == 204

def test_owasp_a06_fraudulent_amounts_and_splits_rejected(client):
    amadou_id, amadou_token = register_and_login(client, "amadou@test.com", "Amadou")
    intrus_id, _ = register_and_login(client, "intrus@test.com", "Intrus")

    grp = client.post("/groups", json={"name": "Voyage"}, headers=auth_header(amadou_token))
    group_id = grp.json()["id"]

    # Montant négatif
    r_neg = client.post(
        f"/groups/{group_id}/expenses",
        json={"title": "Hack", "amount_cents": -500, "paid_by": amadou_id, "splits": [{"user_id": amadou_id, "share_cents": 500}]},
        headers=auth_header(amadou_token),
    )
    assert r_neg.status_code == 422

    # Part négative qui compense
    r_split_neg = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Hack split",
            "amount_cents": 1000,
            "paid_by": amadou_id,
            "splits": [{"user_id": amadou_id, "share_cents": -500}, {"user_id": intrus_id, "share_cents": 1500}],
        },
        headers=auth_header(amadou_token),
    )
    assert r_split_neg.status_code == 422

    # Imputer une dette à quelqu'un hors du groupe
    r_outsider = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "title": "Dette intrus",
            "amount_cents": 1000,
            "paid_by": amadou_id,
            "splits": [{"user_id": intrus_id, "share_cents": 1000}],
        },
        headers=auth_header(amadou_token),
    )
    assert r_outsider.status_code == 400

def test_owasp_a07_jwt_tampering_and_extra_fields_blocked(client):
    # Champ non autorisé à l'inscription (extra="forbid")
    r_extra = client.post(
        "/auth/register",
        json={"email": "hack@test.com", "name": "Hacker", "password": "Password123!", "role": "admin"},
    )
    assert r_extra.status_code == 422

    # Token falsifié avec alg="none"
    forged_token = jwt.encode({"sub": "1", "type": "access"}, key="", algorithm="none")
    assert client.get("/auth/me", headers=auth_header(forged_token)).status_code == 401
    assert client.get("/auth/me").status_code == 401