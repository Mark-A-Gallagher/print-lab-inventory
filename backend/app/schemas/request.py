# request.py (Pydantic schemas)
#
from pydantic import BaseModel, Field

from app.models.print_request import PrintRequestStatus


FILAMENT_TYPES = (
    "PLA",
    "PETG",
    "ABS",
    "ASA",
    "TPU/TPE",
    "Nylon (PA)",
    "Polycarbonate (PC)",
)


class PrintRequestCreate(BaseModel):
    id: int | None = Field(default=None, gt=0)
    requested_by: str = Field(min_length=1, max_length=100)
    project_name: str = Field(min_length=1, max_length=200)
    material_id: int | None = None
    material_type: str | None = None
    material_color: str | None = Field(default=None, max_length=50)
    amount_grams: int = Field(gt=0)
    hours_needed: float = Field(default=1.0, gt=0)
    color_count: int = Field(default=1, ge=1, le=20)


class SpoolReplacement(BaseModel):
    original_spool_id: int
    replacement_spool_id: int
    amount: float


class PrintRequestOut(BaseModel):
    id: int
    requested_by: str
    project_name: str
    material_id: int
    material_type: str | None = None
    material_color: str | None = None
    amount_grams: int
    hours_needed: float = 1.0
    color_count: int
    status: PrintRequestStatus
    machine_id: int | None = None
    spool_replacements: list[SpoolReplacement] = []
    waiting_reason: str | None = None

    model_config = {"from_attributes": True}


class PrintRequestStatusUpdate(BaseModel):
    status: PrintRequestStatus
    machine_id: int | None = None


class PrintRequestUpdate(BaseModel):
    requested_by: str = Field(min_length=1, max_length=100)
    project_name: str = Field(min_length=1, max_length=200)
    material_id: int | None = None
    material_type: str | None = None
    material_color: str | None = Field(default=None, max_length=50)
    amount_grams: int = Field(gt=0)
    hours_needed: float = Field(default=1.0, gt=0)
    color_count: int = Field(default=1, ge=1, le=20)


class PrintRequestDelete(BaseModel):
    confirmation: str = Field(min_length=1)


class ReservationAllocation(BaseModel):
    spool_id: int
    amount: float = Field(gt=0)


class ReservationBatchCreate(BaseModel):
    allocations: list[ReservationAllocation]
    user_id: str = Field(min_length=1, max_length=100)


class ReservationCreate(BaseModel):
    # The print request comes from the URL (/requests/{id}/reserve),
    # so the body only needs the spool to reserve from.
    spool_id: int
    amount: float = Field(gt=0)
    user_id: str = Field(min_length=1, max_length=100)
