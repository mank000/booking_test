from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.utils.limiter import limiter
from app.models.booking import BookingStatus
from app.schemas.booking import BookingCreate, BookingResponse
from app.services import booking as booking_service
from app.utils.logging import get_logger
from app.utils.pagination import PaginationParams

logger = get_logger(__name__)

router = APIRouter(prefix="/bookings")


@router.post("/", response_model=BookingResponse, status_code=201)
@limiter.limit("5/minute")
async def create_booking(
    request: Request,
    data: BookingCreate,
    session: AsyncSession = Depends(get_session),
):
    logger.info(f"Запрос на создание брони: name='{data.name}'")
    return await booking_service.create_booking(session, data)


@router.get("/{id}", response_model=BookingResponse)
async def get_booking_by_id(id: UUID, session: AsyncSession = Depends(get_session)):
    booking = await booking_service.get_by_id(session, id)
    if not booking:
        raise HTTPException(status_code=404, detail="Бронь не найдена")
    return booking


@router.get("/", response_model=list[BookingResponse])
async def get_bookings(
    session: AsyncSession = Depends(get_session),
    pagination: PaginationParams = Depends(PaginationParams),
    status: BookingStatus | None = None,
):
    return await booking_service.get_all(
        session=session,
        skip=pagination.skip,
        limit=pagination.limit,
        status=status,
    )


@router.delete("/{id}", status_code=204)
async def delete_booking(id: UUID, session: AsyncSession = Depends(get_session)):
    booking = await booking_service.delete_booking(session=session, id=id)
    if booking is None:
        raise HTTPException(status_code=404, detail="Бронь не найдена")
    if booking.status != BookingStatus.pending:
        raise HTTPException(status_code=400, detail="Можно отменить только бронь в статусе pending")
