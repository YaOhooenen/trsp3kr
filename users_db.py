from passlib.context import CryptContext
import secrets

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

fake_users_db = {}

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_user_by_username(username: str):
    return fake_users_db.get(username)

def create_user(username: str, password: str):
    if username in fake_users_db:
        return None
    hashed = hash_password(password)
    fake_users_db[username] = {
        "username": username,
        "hashed_password": hashed
    }
    return fake_users_db[username]