from typing import Dict

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from bson import ObjectId

from app.core.security import decode_token
from app.db.client import get_master_db
from app.models.pydantic_schemas import (
    OrganizationCreate,
    OrganizationCreateResponse,
    OrganizationDelete,
    OrganizationOut,
    OrganizationUpdate,
)
from app.services.org_service import OrganizationService

router = APIRouter(prefix="/org", tags=["organization"])
auth_scheme = HTTPBearer(auto_error=False)


async def get_org_service():
    db = get_master_db()
    return OrganizationService(db)


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(auth_scheme),
    service: OrganizationService = Depends(get_org_service),
) -> Dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization",
        )
    token = credentials.credentials
    payload, valid = decode_token(token)
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )

    admin_id = payload.get("admin_id")
    org_id = payload.get("org_id")
    if not admin_id or not org_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload"
        )

    admin = await service.admins.find_one(
        {"_id": ObjectId(admin_id), "org_id": ObjectId(org_id)}
    )
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin not found"
        )
    org = await service.orgs.find_one({"_id": ObjectId(org_id)})
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found"
        )

    return {"admin": admin, "org": org, "payload": payload}


@router.post(
    "/create",
    status_code=status.HTTP_201_CREATED,
    response_model=OrganizationCreateResponse,
)
async def create_org(
    payload: OrganizationCreate, service: OrganizationService = Depends(get_org_service)
):
    try:
        created = await service.create_organization(
            payload.organization_name, payload.email, payload.password
        )
        return {"message": "Organization created", "organization": created}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.get("/get", response_model=OrganizationOut)
async def get_org(organization_name: str, service: OrganizationService = Depends(get_org_service)):
    org = await service.get_by_name(organization_name)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return org


@router.put("/update", response_model=OrganizationOut)
async def update_org(
    payload: OrganizationUpdate,
    service: OrganizationService = Depends(get_org_service),
    ctx=Depends(get_current_admin),
):
    org_doc = ctx["org"]
    org_id = str(org_doc["_id"])
    current_name = org_doc["organization_name"]

    update_payload = payload.dict(exclude_unset=True)
    if not update_payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update",
        )
    try:
        updated = await service.update_organization(org_id, current_name, update_payload)
        return updated
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc


@router.delete("/delete")
async def delete_org(
    payload: OrganizationDelete,
    service: OrganizationService = Depends(get_org_service),
    ctx=Depends(get_current_admin),
):
    org_doc = ctx["org"]
    org_id = str(org_doc["_id"])
    current_name = org_doc["organization_name"]

    if payload.organization_name.lower() != current_name.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your organization",
        )
    await service.delete_organization(org_id, current_name)
    return {"message": "Organization deleted"}

