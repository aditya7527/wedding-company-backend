from datetime import timedelta
from typing import Optional

from app.core.security import create_access_token
from app.services.org_service import OrganizationService


class AuthService:
    def __init__(self, org_service: OrganizationService):
        self.org_service = org_service

    async def login(self, email: str, password: str) -> Optional[str]:
        auth_data = await self.org_service.verify_admin_credentials(email, password)
        if not auth_data:
            return None

        admin = auth_data["admin"]
        org = auth_data["org"]

        token = create_access_token(
            {
                "admin_id": admin["_id"],
                "org_id": org["_id"],
                "organization_name": org["organization_name"],
            },
            expires_delta=timedelta(minutes=60),
        )
        return token

