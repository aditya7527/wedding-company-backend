import logging
from typing import Any, Dict, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.security import hash_password, verify_password
from app.models.mongo_models import now_utc, serialize_id

logger = logging.getLogger(__name__)


def org_collection_name(name: str) -> str:
    return f"org_{name.lower()}"


class OrganizationService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.orgs = db["organizations"]
        self.admins = db["admins"]

    async def ensure_indexes(self) -> None:
        # Unique normalized names and emails to avoid race conditions.
        await self.orgs.create_index(
            "normalized_name", unique=True, name="idx_org_normalized_name"
        )
        await self.admins.create_index(
            "normalized_email", unique=True, name="idx_admin_normalized_email"
        )
        await self.admins.create_index("org_id", name="idx_admin_org_id")

    async def get_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        normalized = name.lower()
        doc = await self.orgs.find_one({"normalized_name": normalized})
        return serialize_id(doc)

    async def create_organization(
        self, organization_name: str, email: str, password: str
    ) -> Dict[str, Any]:
        normalized_name = organization_name.lower()
        normalized_email = email.lower()

        now = now_utc()
        password_hash = hash_password(password)

        try:
            admin_result = await self.admins.insert_one(
                {
                    "email": email,
                    "normalized_email": normalized_email,
                    "password_hash": password_hash,
                    "role": "admin",
                    "org_id": None,
                    "created_at": now,
                }
            )
        except DuplicateKeyError:
            raise ValueError("Admin email already exists")

        admin_id = admin_result.inserted_id
        collection_name = org_collection_name(organization_name)

        org_doc = {
            "organization_name": organization_name,
            "normalized_name": normalized_name,
            "org_collection_name": collection_name,
            "admin_user_id": admin_id,
            "created_at": now,
            "updated_at": now,
            "connection": None,
            "notes": None,
        }
        try:
            org_result = await self.orgs.insert_one(org_doc)
        except DuplicateKeyError:
            # rollback admin if org duplicate
            await self.admins.delete_one({"_id": admin_id})
            raise ValueError("Organization already exists")

        await self.admins.update_one(
            {"_id": admin_id}, {"$set": {"org_id": org_result.inserted_id}}
        )

        # Create the organization specific collection
        try:
            await self.db.create_collection(collection_name)
        except Exception as exc:
            # collection may already exist; log and continue
            logger.info("Collection %s creation skipped: %s", collection_name, exc)

        created = await self.orgs.find_one({"_id": org_result.inserted_id})
        return serialize_id(created)

    async def migrate_collection(
        self, old_name: str, new_name: str, keep_old: bool = False
    ) -> None:
        old_collection_name = org_collection_name(old_name)
        new_collection_name = org_collection_name(new_name)

        old_coll = self.db[old_collection_name]
        new_coll = self.db[new_collection_name]

        try:
            await self.db.create_collection(new_collection_name)
        except Exception as exc:
            logger.info("Collection %s create skipped: %s", new_collection_name, exc)

        cursor = old_coll.find({})
        docs = []
        async for doc in cursor:
            doc.pop("_id", None)  # avoid duplicate _id on insert_many
            docs.append(doc)
            # Insert in batches to avoid large memory
            if len(docs) >= 500:
                await new_coll.insert_many(docs)
                docs = []
        if docs:
            await new_coll.insert_many(docs)

        if not keep_old:
            await old_coll.drop()

    async def update_organization(
        self,
        org_id: str,
        current_name: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        now = now_utc()
        keep_old = payload.pop("keep_old_collection", False)
        changed = False

        new_name = payload.get("organization_name")
        if new_name and new_name.lower() != current_name.lower():
            normalized_new = new_name.lower()
            # Ensure name unused
            existing = await self.orgs.find_one(
                {"normalized_name": normalized_new, "_id": {"$ne": ObjectId(org_id)}}
            )
            if existing:
                raise ValueError("Organization name already exists")
            await self.migrate_collection(current_name, new_name, keep_old)
            updates["organization_name"] = new_name
            updates["normalized_name"] = normalized_new
            updates["org_collection_name"] = org_collection_name(new_name)
            changed = True

        if "email" in payload and payload["email"]:
            normalized_email = payload["email"].lower()
            try:
                await self.admins.update_one(
                    {"org_id": ObjectId(org_id)},
                    {
                        "$set": {
                            "email": payload["email"],
                            "normalized_email": normalized_email,
                        }
                    },
                )
            except DuplicateKeyError:
                raise ValueError("Admin email already exists")
            changed = True

        if "password" in payload and payload["password"]:
            new_hash = hash_password(payload["password"])
            await self.admins.update_one(
                {"org_id": ObjectId(org_id)}, {"$set": {"password_hash": new_hash}}
            )
            changed = True

        if "notes" in payload:
            updates["notes"] = payload["notes"]
            changed = True
        if "connection" in payload:
            updates["connection"] = payload["connection"]
            changed = True

        if updates or changed:
            updates["updated_at"] = now
            if updates:
                await self.orgs.update_one({"_id": ObjectId(org_id)}, {"$set": updates})
            else:
                await self.orgs.update_one(
                    {"_id": ObjectId(org_id)}, {"$set": {"updated_at": now}}
                )

        updated = await self.orgs.find_one({"_id": ObjectId(org_id)})
        return serialize_id(updated)

    async def delete_organization(self, org_id: str, name: str) -> None:
        # Drop collections belonging to org (including possible legacy names)
        collection_prefix = f"org_{name.lower()}"
        for coll_name in await self.db.list_collection_names():
            if coll_name.startswith(collection_prefix):
                await self.db[coll_name].drop()

        await self.admins.delete_many({"org_id": ObjectId(org_id)})
        await self.orgs.delete_one({"_id": ObjectId(org_id)})

    async def verify_admin_credentials(
        self, email: str, password: str
    ) -> Optional[Dict[str, Any]]:
        admin = await self.admins.find_one({"normalized_email": email.lower()})
        if not admin:
            return None
        if not verify_password(password, admin.get("password_hash", "")):
            return None

        org = await self.orgs.find_one({"_id": admin.get("org_id")})
        if not org:
            return None

        admin_doc = serialize_id(admin)
        org_doc = serialize_id(org)
        return {"admin": admin_doc, "org": org_doc}

