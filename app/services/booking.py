import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import Booking, BookingStatus
from app.schemas.booking import BookingCreate
from app.utils.logging import get_logger

logger = get_logger(__name__)


async def create_booking(session: AsyncSession, data: BookingCreate) -> Booking:
    booking = Booking(
        id=uuid.uuid4(),
        name=data.name,
        scheduled_at=data.scheduled_at,
        service_type=data.service_type,
    )
    session.add(booking)
    await session.commit()
    await session.refresh(booking)
    logger.info(f"Бронь создана: id={booking.id}, name='{booking.name}'")

    from app.tasks.booking import send_booking_confirmation
    await send_booking_confirmation.kiq(str(booking.id))

    return booking


async def get_by_id(session: AsyncSession, id: uuid.UUID) -> Booking | None:
    stmt = select(Booking).where(Booking.id == id)
    result = await session.execute(stmt)
    booking = result.scalar_one_or_none()
    if not booking:
        logger.warning(f"Бронь не найдена: id={id}")
    return booking


async def get_all(
    session: AsyncSession,
    skip: int,
    limit: int,
    status: BookingStatus | None = None,
) -> list[Booking]:
    stmt = select(Booking)
    if status:
        stmt = stmt.where(Booking.status == status)
    stmt = stmt.offset(skip).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


async def delete_booking(session: AsyncSession, id: uuid.UUID) -> Booking | None:
    stmt = select(Booking).where(Booking.id == id)
    result = await session.execute(stmt)
    booking = result.scalar_one_or_none()
    if not booking:
        logger.warning(f"Попытка удалить несуществующую бронь: id={id}")
        return None
    if booking.status != BookingStatus.pending:
        logger.warning(f"Попытка удалить бронь не в статусе pending: id={id}, status={booking.status}")
        return booking
    await session.delete(booking)
    await session.commit()
    logger.info(f"Бронь удалена: id={id}")
    return booking
