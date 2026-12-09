def register_and_login(
    client,
    email: str,
    name: str,
    password: str = "MotDePasseSolide123!",
) -> tuple[int, str]:
    registered = client.post(
        "/auth/register",
        json={"email": email, "name": name, "password": password},
    )
    assert registered.status_code == 201
    data = registered.json()
    assert "password" not in data
    assert "password_hash" not in data

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    body = login.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    return data["id"], body["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
