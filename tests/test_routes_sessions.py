import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, MagicMock, AsyncMock
from main import app
from database import get_db


@pytest.mark.asyncio
async def test_get_sessions_returns_list():
    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=MagicMock(
        scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    ))

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/sessions")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_get_session_not_found():
    mock_db = AsyncMock()
    mock_db.get = AsyncMock(return_value=None)

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/sessions/999")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_upload_material_returns_oss_url():
    mock_db = AsyncMock()
    mock_db.get = AsyncMock(return_value=MagicMock())
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with patch("routers.sessions.get_oss_client") as mock_oss:
            mock_oss.return_value.upload_file.return_value = "https://oss.example.com/mat.jpg"

            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/sessions/1/materials",
                    files={"file": ("test.jpg", b"imagedata", "image/jpeg")},
                    data={"type": "image", "tool": "midjourney"},
                )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()
    assert "oss_url" in data
    assert data["oss_url"] == "https://oss.example.com/mat.jpg"


@pytest.mark.asyncio
async def test_upload_material_session_not_found():
    mock_db = AsyncMock()
    mock_db.get = AsyncMock(return_value=None)

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/sessions/999/materials",
                files={"file": ("test.jpg", b"imagedata", "image/jpeg")},
                data={"type": "image", "tool": "midjourney"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
