from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash('dummy-password-never-used-for-login')


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    try:
        return password_hash.verify(password, encoded)
    except (ValueError, TypeError):
        return False


def signing_key() -> str:
    secret = get_settings().jwt_secret
    if secret is None or len(secret.get_secret_value()) < 32 or secret.get_secret_value().startswith('GENERER_'):
        raise RuntimeError('Configurez JWT_SECRET avec au moins 32 caracteres dans backend/.env')
    return secret.get_secret_value()


def create_token(user_id: int, password_setup: bool = False) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {'sub': str(user_id), 'iat': now, 'exp': now + timedelta(minutes=get_settings().access_token_minutes),
         'password_setup': password_setup},
        signing_key(), algorithm='HS256',
    )


def read_token(token: str) -> tuple[int, bool]:
    data = jwt.decode(token, signing_key(), algorithms=['HS256'], options={'require': ['sub', 'iat', 'exp']})
    return int(data['sub']), bool(data.get('password_setup', False))
