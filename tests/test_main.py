import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def test_app_starts(client: AsyncClient):
    response = await client.get("/api/v1/bookings/")
    assert response.status_code == 200
