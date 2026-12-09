from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from app.core.config import settings

# Recommended utilise Argon2id par défaut. HS256 est imposé ici, indépendamment
# d'une variable d'environnement, pour bloquer alg=none et les algorithmes faibles.
password_hasher = PasswordHash.recommended()
_JWT_ALGORITHM = "HS256"
# Vérification factice si l'email est inconnu : même coût qu'un vrai hash (pas d'oracle temporel).
_DUMMY_PASSWORD_HASH = password_hasher.hash("not-a-real-password")

def hash_password(plain_password: str) -> str:
    return password_hasher.hash(plain_password)

def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    try:
        valid = password_hasher.verify(plain_password, hashed_password or _DUMMY_PASSWORD_HASH)
    except Exception:
        return False
    return bool(hashed_password) and valid

def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=_JWT_ALGORITHM)

def decode_access_token(token: str) -> int | None:
    try:
        # On impose l'algorithme côté serveur (bloque l'attaque alg=none)
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[_JWT_ALGORITHM],
        )
        if payload.get("type") != "access":
            return None
        sub = payload.get("sub")
        return int(sub) if sub is not None else None
    except (jwt.InvalidTokenError, ValueError):
        return None