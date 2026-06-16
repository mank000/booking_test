from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.booking import BookingStatus, ServiceType


class BookingCreate(BaseModel):
    name: str
    scheduled_at: datetime
    service_type: ServiceType


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    scheduled_at: datetime
    service_type: ServiceType
    status: BookingStatus
    created_at: datetime
