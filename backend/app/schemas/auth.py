
import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    organization_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(min_length=1, max_length=50)

    @field_validator("name", "organization_name", "role")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field is required.")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[+0-9() -]{7,20}", value):
            raise ValueError("Enter a valid phone number.")
        if sum(char.isdigit() for char in value) < 7:
            raise ValueError("Phone number must contain at least 10 digits.")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must contain an uppercase letter.")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must contain a lowercase letter.")
        if not re.search(r"\d", value):
            raise ValueError("Password must contain a number.")
        if not re.search(r"[^A-Za-z0-9]", value):
            raise ValueError("Password must contain a special character.")
        return value


class RegisterResponse(BaseModel):
    message: str
    user_id: int
    name: str
    email: EmailStr
    role: str

    model_config = ConfigDict(from_attributes=True)
