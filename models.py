from pydantic import BaseModel

# 6.2
class UserBase(BaseModel):
    username: str

class User(UserBase):
    password: str

class UserInDB(UserBase):
    hashed_password: str

# 8.2
class TodoCreate(BaseModel):
    title: str
    description: str

class TodoUpdate(BaseModel):
    title: str
    description: str
    completed: bool

class TodoOut(BaseModel):
    id: int
    title: str
    description: str
    completed: bool