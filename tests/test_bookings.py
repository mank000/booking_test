from datetime import datetime

import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch


pytestmark = pytest.mark.asyncio


# ── POST /bookings ────────────────────────────────────────────────────────────

async def test_create_booking(client: AsyncClient, booking_data: dict):
    with patch("app.tasks.booking.send_booking_confirmation.kiq", new_callable=AsyncMock):
        response = await client.post("/api/v1/bookings/", json=booking_data)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == booking_data["name"]
    assert body["service_type"] == booking_data["service_type"]
    assert body["status"] == "pending"
    assert "id" in body


async def test_create_booking_invalid_data(client: AsyncClient):
    response = await client.post("/api/v1/bookings/", json={"name": "Только имя"})
    assert response.status_code == 422


# ── GET /bookings/{id} ────────────────────────────────────────────────────────

async def test_get_booking_by_id(client: AsyncClient, booking_data: dict):
    with patch("app.tasks.booking.send_booking_confirmation.kiq", new_callable=AsyncMock):
        create = await client.post("/api/v1/bookings/", json=booking_data)
    booking_id = create.json()["id"]

    response = await client.get(f"/api/v1/bookings/{booking_id}")
    assert response.status_code == 200
    assert response.json()["id"] == booking_id


async def test_get_booking_not_found(client: AsyncClient):
    response = await client.get("/api/v1/bookings/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


# ── GET /bookings ─────────────────────────────────────────────────────────────

async def test_get_bookings_list(client: AsyncClient, booking_data: dict):
    with patch("app.tasks.booking.send_booking_confirmation.kiq", new_callable=AsyncMock):
        await client.post("/api/v1/bookings/", json=booking_data)
        await client.post("/api/v1/bookings/", json=booking_data)

    response = await client.get("/api/v1/bookings/")
    assert response.status_code == 200
    assert len(response.json()) == 2


async def test_get_bookings_filter_by_status(client: AsyncClient, booking_data: dict):
    with patch("app.tasks.booking.send_booking_confirmation.kiq", new_callable=AsyncMock):
        await client.post("/api/v1/bookings/", json=booking_data)

    response = await client.get("/api/v1/bookings/?status=pending")
    assert response.status_code == 200
    assert all(b["status"] == "pending" for b in response.json())

    response = await client.get("/api/v1/bookings/?status=confirmed")
    assert response.status_code == 200
    assert len(response.json()) == 0


# ── DELETE /bookings/{id} ─────────────────────────────────────────────────────

async def test_delete_pending_booking(client: AsyncClient, booking_data: dict):
    with patch("app.tasks.booking.send_booking_confirmation.kiq", new_callable=AsyncMock):
        create = await client.post("/api/v1/bookings/", json=booking_data)
    booking_id = create.json()["id"]

    response = await client.delete(f"/api/v1/bookings/{booking_id}")
    assert response.status_code == 204


async def test_delete_booking_not_found(client: AsyncClient):
    response = await client.delete("/api/v1/bookings/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


# ── Воркер ────────────────────────────────────────────────────────────────────

async def test_worker_confirms_booking(session):
    from contextlib import asynccontextmanager
    from app.models.booking import Booking, BookingStatus, ServiceType
    from app.tasks.booking import _update_status
    import uuid

    booking = Booking(
        id=uuid.uuid4(),
        name="Иван Иванов",
        scheduled_at=datetime(2026, 12, 1, 10, 0, 0),
        service_type=ServiceType.meeting,
    )
    session.add(booking)
    await session.commit()

    @asynccontextmanager
    async def mock_session_factory():
        yield session

    with patch("app.tasks.booking.AsyncSessionLocal", mock_session_factory):
        await _update_status(str(booking.id), BookingStatus.confirmed)

    await session.refresh(booking)
    assert booking.status == BookingStatus.confirmed


async def test_worker_idempotent(session):
    from contextlib import asynccontextmanager
    from app.models.booking import Booking, BookingStatus, ServiceType
    from app.tasks.booking import _update_status
    import uuid

    booking = Booking(
        id=uuid.uuid4(),
        name="Иван Иванов",
        scheduled_at=datetime(2026, 12, 1, 10, 0, 0),
        service_type=ServiceType.meeting,
        status=BookingStatus.confirmed,
    )
    session.add(booking)
    await session.commit()

    @asynccontextmanager
    async def mock_session_factory():
        yield session

    with patch("app.tasks.booking.AsyncSessionLocal", mock_session_factory):
        await _update_status(str(booking.id), BookingStatus.confirmed)

    await session.refresh(booking)
    assert booking.status == BookingStatus.confirmed
