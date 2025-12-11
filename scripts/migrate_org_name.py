"""
Simple manual migration script to rename an organization and migrate data.

Usage:
    python scripts/migrate_org_name.py --old acme --new acme-new [--keep-old]
"""
import argparse
import asyncio
import logging

from app.db.client import get_master_db, close_client
from app.services.org_service import OrganizationService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def migrate(old: str, new: str, keep_old: bool = False):
    db = get_master_db()
    service = OrganizationService(db)
    await service.ensure_indexes()

    org = await service.get_by_name(old)
    if not org:
        raise SystemExit(f"Organization {old} not found")

    await service.migrate_collection(old, new, keep_old)
    await service.orgs.update_one(
        {"_id": org["_id"]},
        {
            "$set": {
                "organization_name": new,
                "normalized_name": new.lower(),
                "org_collection_name": f"org_{new.lower()}",
            }
        },
    )
    logger.info("Migration complete")


def main():
    parser = argparse.ArgumentParser(description="Rename organization")
    parser.add_argument("--old", required=True, help="Old organization name")
    parser.add_argument("--new", required=True, help="New organization name")
    parser.add_argument("--keep-old", action="store_true", help="Keep old collection")
    args = parser.parse_args()

    asyncio.run(migrate(args.old, args.new, args.keep_old))
    asyncio.run(close_client())


if __name__ == "__main__":
    main()

