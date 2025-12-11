from datetime import datetime
from typing import Any, Dict

from bson import ObjectId


def now_utc() -> datetime:
    return datetime.utcnow()


def serialize_id(document: Dict[str, Any]) -> Dict[str, Any]:
    if document is None:
        return document
    doc = document.copy()
    if "_id" in doc and isinstance(doc["_id"], ObjectId):
        doc["_id"] = str(doc["_id"])
    if "admin_user_id" in doc and isinstance(doc["admin_user_id"], ObjectId):
        doc["admin_user_id"] = str(doc["admin_user_id"])
    if "org_id" in doc and isinstance(doc["org_id"], ObjectId):
        doc["org_id"] = str(doc["org_id"])
    return doc

