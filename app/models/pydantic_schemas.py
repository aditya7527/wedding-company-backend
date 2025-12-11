from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class OrganizationCreate(BaseModel):
    organization_name: str = Field(
        ...,
        regex=r"^[a-zA-Z0-9-]{3,64}$",
        description="Alphanumeric and hyphen, 3-64 chars.",
    )
    email: EmailStr
    password: str = Field(..., min_length=8)


class OrganizationUpdate(BaseModel):
    organization_name: Optional[str] = Field(
        None, regex=r"^[a-zA-Z0-9-]{3,64}$"
    )
    email: Optional[EmailStr]
    password: Optional[str] = Field(None, min_length=8)
    notes: Optional[str] = None
    connection: Optional[str] = None
    keep_old_collection: bool = False


class OrganizationOut(BaseModel):
    id: str = Field(..., alias="_id")
    organization_name: str
    org_collection_name: str
    admin_user_id: str
    created_at: datetime
    updated_at: datetime
    connection: Optional[str] = None
    notes: Optional[str] = None

    class Config:
        populate_by_name = True


class OrganizationCreateResponse(BaseModel):
    message: str
    organization: OrganizationOut


class OrganizationDelete(BaseModel):
    organization_name: str = Field(
        ...,
        regex=r"^[a-zA-Z0-9-]{3,64}$",
    )


class AdminLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AdminContext(BaseModel):
    admin_id: str
    org_id: str
    organization_name: str

