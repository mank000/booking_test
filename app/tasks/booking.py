import uuid
from random import random

from app.broker import broker
from app.core.database import AsyncSessionLocal
from app.models.booking import Booking, BookingStatus
from app.utils.logging import get_logger

logger = get_logger(__name__)


async def _update_status(booking_id: str, status: BookingStatus):
    async with AsyncSessionLocal() as session:
        booking = await session.get(Booking, uuid.UUID(booking_id))
        if booking:
            booking.status = status
            await session.commit()
            logger.info(f"Статус встречи изменён на {status.value}: id={booking_id}")


@broker.task(retry_on_error=True)
async def send_booking_confirmation(booking_id: str):
    logger.info(f"Отправка подтверждения встречи: id={booking_id}")

    async with AsyncSessionLocal() as session:
        booking = await session.get(Booking, uuid.UUID(booking_id))
        if not booking:
            logger.warning(f"Встреча не найдена, задача пропущена: id={booking_id}")
            return
        if booking.status == BookingStatus.confirmed:
            logger.info(f"Встреча уже подтверждена, повтор пропущен: id={booking_id}")
            return

    if random() < 0.15:
        await _update_status(booking_id, BookingStatus.failed)
        logger.warning(f"Сбой внешнего сервиса: id={booking_id}")
        raise Exception("Внешний сервис недоступен")

    await _update_status(booking_id, BookingStatus.confirmed)
    logger.info(f"Подтверждение успешно отправлено: id={booking_id}")
