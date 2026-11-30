import httpx
import pytest
from starlette import status

from app.main import app


@pytest.mark.anyio
async def test_health() -> None:
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "OK"}
