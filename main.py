from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials, HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import secrets
import jwt
from datetime import datetime, timezone, timedelta
import sqlite3
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "mysecretkey")
JWT_ALG = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXP = int(os.getenv("JWT_EXPIRATION_MINUTES", 30))

security_basic = HTTPBasic()
security_bearer = HTTPBearer()

fake_users_db = {}

class User(BaseModel):
    username: str
    password: str

class TodoCreate(BaseModel):
    title: str
    description: str

class TodoUpdate(BaseModel):
    title: str
    description: str
    completed: bool

def get_user_by_username(username: str):
    return fake_users_db.get(username)

def create_user(username: str, password: str):
    if username in fake_users_db:
        return None
    fake_users_db[username] = {
        "username": username,
        "password": password
    }
    return fake_users_db[username]

def auth_user(credentials: HTTPBasicCredentials = Depends(security_basic)):
    user = get_user_by_username(credentials.username)
    if not user or not secrets.compare_digest(credentials.password, user["password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return user

def create_jwt_token(username: str):
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXP)
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def decode_jwt_token(token: str):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security_bearer)):
    username = decode_jwt_token(credentials.credentials)
    if username is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = get_user_by_username(username)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def get_db_connection():
    conn = sqlite3.connect("app.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                completed BOOLEAN NOT NULL DEFAULT 0
            )
        """)

init_db()

@app.post("/register")
def register(user: User):
    if get_user_by_username(user.username):
        raise HTTPException(status_code=409, detail="User already exists")
    create_user(user.username, user.password)
    return {"message": "New user created"}

@app.get("/login-basic")
def login_basic(user: dict = Depends(auth_user)):
    return {"message": f"Welcome, {user['username']}!"}

@app.post("/login")
def login(user: User):
    db_user = get_user_by_username(user.username)
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    if not secrets.compare_digest(user.password, db_user["password"]):
        raise HTTPException(status_code=401, detail="Authorization failed")
    token = create_jwt_token(user.username)
    return {"access_token": token, "token_type": "bearer"}

@app.get("/protected_resource")
def protected_resource(current_user=Depends(get_current_user)):
    return {"message": "Access granted"}

@app.post("/register-sqlite")
def register_sqlite(user: User):
    conn = get_db_connection()
    try:
        conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", (user.username, user.password))
        conn.commit()
        return {"message": "User registered successfully!"}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Username already exists")
    finally:
        conn.close()

@app.post("/todos", status_code=201)
def create_todo(todo: TodoCreate):
    conn = get_db_connection()
    cursor = conn.execute(
        "INSERT INTO todos (title, description, completed) VALUES (?, ?, ?)",
        (todo.title, todo.description, False)
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return {"id": new_id, "title": todo.title, "description": todo.description, "completed": False}

@app.get("/todos/{todo_id}")
def read_todo(todo_id: int):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Todo not found")
    return dict(row)

@app.put("/todos/{todo_id}")
def update_todo(todo_id: int, todo: TodoUpdate):
    conn = get_db_connection()
    conn.execute(
        "UPDATE todos SET title = ?, description = ?, completed = ? WHERE id = ?",
        (todo.title, todo.description, todo.completed, todo_id)
    )
    conn.commit()
    row = conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Todo not found")
    return dict(row)

@app.delete("/todos/{todo_id}")
def delete_todo(todo_id: int):
    conn = get_db_connection()
    conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    conn.commit()
    conn.close()
    return {"message": "Todo deleted successfully"}

@app.get("/")
def root():
    return {"status": "ok"}