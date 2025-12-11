from fastapi import APIRouter, Depends, HTTPException, status

from app.models.pydantic_schemas import AdminLogin, TokenResponse
from app.services.auth_service import AuthService
from app.services.org_service import OrganizationService
from app.db.client import get_master_db


router = APIRouter(prefix="/admin", tags=["admin"])


async def get_org_service():
    from app.db.client import get_master_db

    db = get_master_db()
    return OrganizationService(db)


async def get_auth_service(
    org_service: OrganizationService = Depends(get_org_service),
) -> AuthService:
    return AuthService(org_service)


@router.post("/login", response_model=TokenResponse)
async def admin_login(
    payload: AdminLogin, service: AuthService = Depends(get_auth_service)
):
    token = await service.login(payload.email, payload.password)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    return {"access_token": token, "token_type": "bearer"}

