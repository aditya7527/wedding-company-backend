"""
Seed a sample document into an existing organization collection.

Usage:
    python scripts/seed_sample.py --org acme --data '{"welcome": true}'
"""
import argparse
import json
import asyncio

from app.db.client import get_master_db, close_client
from app.services.org_service import org_collection_name


async def seed(org: str, data: str):
    db = get_master_db()
    collection = db[org_collection_name(org)]
    payload = json.loads(data)
    await collection.insert_one(payload)


def main():
    parser = argparse.ArgumentParser(description="Seed sample data into an org collection")
    parser.add_argument("--org", required=True, help="Organization name (e.g., acme)")
    parser.add_argument(
        "--data",
        required=True,
        help='JSON string of document to insert (e.g., \'{"welcome": true}\')',
    )
    args = parser.parse_args()
    asyncio.run(seed(args.org, args.data))
    asyncio.run(close_client())


if __name__ == "__main__":
    main()

