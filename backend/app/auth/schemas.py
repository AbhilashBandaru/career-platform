from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

NewPassword = Field(min_length=10, max_length=128)
AnyPassword = Field(min_length=1, max_length=128)


class Register(BaseModel):
    email: EmailStr
    password: str = NewPassword


class Login(BaseModel):
    email: EmailStr
    password: str = AnyPassword


class ChangePassword(BaseModel):
    current_password: str = AnyPassword
    new_password: str = NewPassword


class DeleteAccount(BaseModel):
    password: str = AnyPassword


class Account(BaseModel):
    email: str
    created_at: datetime


class SignedIn(BaseModel):
    user: Account
    csrf_token: str
