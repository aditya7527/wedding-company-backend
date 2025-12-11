import os
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from asgi_lifespan import LifespanManager

# Default test env; can be overridden externally (e.g., Atlas URI).
os.environ.setdefault("MONGO_URI", "mongodb://localhost:27017")
os.environ.setdefault("MASTER_DB", "test_org_master_db")
os.environ.setdefault("JWT_SECRET", "testsecret")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")

from app.main import create_app  # noqa: E402
from app.db.client import get_master_db, close_client  # noqa: E402


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def app():
    return create_app()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def clean_db():
    db = get_master_db()
    # drop all collections before/after session
    async def drop():
        for name in await db.list_collection_names():
            await db[name].drop()

    await drop()
    yield
    await drop()
    await close_client()


@pytest_asyncio.fixture
async def client(app):
    async with LifespanManager(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac


@pytest.mark.anyio
async def test_full_org_lifecycle(client):
    create_payload = {
        "organization_name": "acme",
        "email": "admin@acme.com",
        "password": "StrongPass123!",
    }
    resp = await client.post("/api/v1/org/create", json=create_payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["organization"]["organization_name"] == "acme"
    org_id = data["organization"]["_id"]

    # login
    resp = await client.post(
        "/api/v1/admin/login",
        json={"email": create_payload["email"], "password": create_payload["password"]},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # get org
    resp = await client.get("/api/v1/org/get", params={"organization_name": "acme"})
    assert resp.status_code == 200
    assert resp.json()["org_collection_name"] == "org_acme"

    # seed data to old collection
    db = get_master_db()
    await db["org_acme"].insert_one({"sample": True})

    # update name and password
    resp = await client.put(
        "/api/v1/org/update",
        json={"organization_name": "acme-new", "password": "NewPass123!"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    updated = resp.json()
    assert updated["organization_name"] == "acme-new"
    assert updated["org_collection_name"] == "org_acme-new"

    # ensure migration happened
    docs = await db["org_acme-new"].count_documents({})
    assert docs == 1
    assert "org_acme" not in await db.list_collection_names()

    # delete org
    resp = await client.request(
        "DELETE",
        "/api/v1/org/delete",
        json={"organization_name": "acme-new"},
        headers=headers,
    )
    assert resp.status_code == 200

    # ensure cleanup
    resp = await client.get("/api/v1/org/get", params={"organization_name": "acme-new"})
    assert resp.status_code == 404
    assert "org_acme-new" not in await db.list_collection_names()

