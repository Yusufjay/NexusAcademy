import re
from typing import List, Optional
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.shortcuts import get_object_or_404
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError
from pydantic import field_validator

api = NinjaAPI(title="NinjaAPI", version="1.0.0")

# SCHEMAS (Request Body & Response Format)

class HelloSchema(Schema):
    name: str = "World"

class CalcPostSchema(Schema):
    nil1: int
    opr: str
    nil2: int

class RegisterSchema(Schema):
    username: str
    password: str
    email: str
    first_name: Optional[str] = ""
    last_name: Optional[str] = ""

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8 or not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            raise ValueError("Password harus lebih dari 8 karakter dan harus mengandung huruf dan angka")
        return v

class UserUpdateSchema(Schema):
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None

class UserOutSchema(Schema):
    id: int
    username: str
    first_name: str
    last_name: str
    email: str


# ENDPOINTS PERTEMUAN 8 (GET, POST, PUT, DELETE)

# 1. GET Hello
@api.get("/hello")
def helloapi(request, name: str = "Mahasiswa"):
    return {"message": f"Hello, {name}!"}

# 2. GET Calculator (Path Parameters)
@api.get("/calc/{nil1}/{opr}/{nil2}")
def calculator(request, nil1: int, opr: str, nil2: int):
    if opr == "+":
        hasil = nil1 + nil2
    elif opr == "-":
        hasil = nil1 - nil2
    elif opr in ["x", "*"]:
        hasil = nil1 * nil2
    elif opr == ":":
        if nil2 == 0:
            raise HttpError(400, "Tidak bisa dibagi dengan nol")
        hasil = nil1 / nil2
    else:
        raise HttpError(400, "Operator tidak dikenali (gunakan +, -, x, atau :)")

    return {
        "nilai1": nil1,
        "nilai2": nil2,
        "operator": opr,
        "hasil": hasil
    }

# 3. POST Hello
@api.post("/hello/")
def hellopost(request, data: HelloSchema):
    return {"message": f"Hello via POST, {data.name}!"}

# 4. PUT Update User
@api.put("/users/{id}")
def userupdate(request, id: int, data: UserUpdateSchema):
    user = get_object_or_404(User, id=id)
    for attr, value in data.dict(exclude_unset=True).items():
        if value is not None:
            setattr(user, attr, value)
    user.save()
    return {
        "status": "success",
        "message": f"User ID {id} berhasil diperbarui",
        "data": {
            "id": user.id,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email
        }
    }

# 5. DELETE Hapus User
@api.delete("/users/{id}")
def userdelete(request, id: int):
    user = get_object_or_404(User, id=id)
    uname = user.username
    user.delete()
    return {"status": "success", "message": f"User '{uname}' (ID: {id}) berhasil dihapus"}

# 6. POST Calculator (Body JSON)
@api.post("/calc")
def postcalc(request, data: CalcPostSchema):
    if data.opr == "+":
        hasil = data.nil1 + data.nil2
    elif data.opr == "-":
        hasil = data.nil1 - data.nil2
    elif data.opr in ["x", "*"]:
        hasil = data.nil1 * data.nil2
    elif data.opr in [":", "/"]:
        hasil = data.nil1 / data.nil2 if data.nil2 != 0 else 0
    else:
        raise HttpError(400, "Operator tidak valid")

    return {
        "nilai1": data.nil1,
        "nilai2": data.nil2,
        "operator": data.opr,
        "hasil": hasil
    }

# 7. POST Register User Baru
@api.post("/register/")
def register(request, data: RegisterSchema):
    if User.objects.filter(username=data.username).exists():
        raise HttpError(400, "Username sudah terdaftar")

    user = User.objects.create(
        username=data.username,
        email=data.email,
        first_name=data.first_name,
        last_name=data.last_name,
        password=make_password(data.password)
    )
    return {
        "status": "success",
        "message": "Registrasi pengguna berhasil",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "last_name": user.last_name
        }
    }

# 8. GET List Users
@api.get("/users", response=List[UserOutSchema])
def list_users(request):
    return User.objects.all()