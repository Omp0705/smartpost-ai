from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


SlotValue = Literal["10_12", "12_02", "02_04", "04_06"]
AddressType = Literal["HOME", "OFFICE", "SHOP"]


class TimeSlotPredictionRequest(BaseModel):
    customer_id: str = Field(..., min_length=1, examples=["CUST0416"])
    area: str = Field(..., min_length=1, examples=["Nehru Place"])
    pin_code_cluster: str = Field(..., min_length=1, examples=["110019"])
    address_type: AddressType = Field(..., examples=["OFFICE"])
    initial_sender_slot: SlotValue = Field(..., examples=["10_12"])
    booking_date: date = Field(..., examples=["2026-03-10"])
    delivery_date: date = Field(..., examples=["2026-03-12"])
    previous_failed_attempts: int = Field(0, ge=0, examples=[0])
    attempt_number: int = Field(1, ge=1, examples=[1])
    candidate_slots: list[SlotValue] | None = Field(
        default=None,
        description="Optional subset of slots to rank. Defaults to all supported slots.",
        examples=[["10_12", "12_02"]],
    )

    @field_validator("delivery_date")
    @classmethod
    def validate_delivery_date(cls, value: date, info) -> date:
        booking_date = info.data.get("booking_date")
        if booking_date and value < booking_date:
            raise ValueError("delivery_date must be on or after booking_date")
        return value


class SlotPredictionResult(BaseModel):
    slot: SlotValue
    probability: float = Field(..., ge=0.0, le=1.0)


class TimeSlotPredictionResponse(BaseModel):
    model_version: str
    recommended_slot: SlotPredictionResult
    fallback_slot: SlotPredictionResult | None
    rankings: list[SlotPredictionResult]
