from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


SlotValue = Literal["10_12", "12_02", "02_04", "04_06"]


def _normalize_slot_value(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = str(value).strip().upper()
    mapping = {
        "10_12": "10_12",
        "12_02": "12_02",
        "02_04": "02_04",
        "04_06": "04_06",
        "SLOT_10_12": "10_12",
        "SLOT_12_02": "12_02",
        "SLOT_02_04": "02_04",
        "SLOT_04_06": "04_06",
    }
    if normalized not in mapping:
        raise ValueError("Unsupported slot value")
    return mapping[normalized]


class ParcelDTO(BaseModel):
    id: str = Field(..., min_length=1)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    tracking_number: str | None = None
    preferred_slot: SlotValue | None = None
    predicted_slot: SlotValue | None = None
    delivery_date: date | None = None
    address_label: str | None = None

    @field_validator("preferred_slot", "predicted_slot", mode="before")
    @classmethod
    def normalize_slot_values(cls, value: str | None) -> str | None:
        return _normalize_slot_value(value)


class RoutingConfig(BaseModel):
    radius_km: float = Field(3.0, gt=0.0, le=100.0)
    min_parcels_per_beat: int = Field(3, ge=1, le=500)
    orphan_assignment_radius_km: float = Field(5.0, gt=0.0, le=100.0)


class AssignedParcel(BaseModel):
    id: str
    lat: float
    lng: float
    cluster_id: int
    beat_key: str


class BeatSummary(BaseModel):
    cluster_id: int
    beat_key: str
    shipment_count: int
    shipment_ids: list[str]
    centroid_lat: float
    centroid_lng: float


class RoutingRequest(BaseModel):
    office_id: str | None = None
    parcels: list[ParcelDTO]
    config: RoutingConfig = Field(default_factory=RoutingConfig)


class RoutingResponse(BaseModel):
    office_id: str | None = None
    assigned_parcels: list[AssignedParcel]
    beat_summaries: list[BeatSummary]


class OfficeLocation(BaseModel):
    office_id: str = Field(..., min_length=1)
    office_name: str | None = None
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class BeatVehicleInfo(BaseModel):
    beat_id: str | None = None
    beat_code: str | None = None
    assigned_postman_id: str | None = None
    vehicle_label: str | None = None
    shift_start: str = "09:00"
    shift_end: str = "18:00"
    service_time_sec: int = Field(180, ge=0, le=3600)

    @field_validator("shift_start", "shift_end")
    @classmethod
    def validate_shift_time(cls, value: str) -> str:
        parts = value.split(":")
        if len(parts) != 2:
            raise ValueError("Shift times must be in HH:MM format")

        hour, minute = parts
        if not (hour.isdigit() and minute.isdigit()):
            raise ValueError("Shift times must be in HH:MM format")

        parsed_hour = int(hour)
        parsed_minute = int(minute)
        if not (0 <= parsed_hour <= 23 and 0 <= parsed_minute <= 59):
            raise ValueError("Shift times must be valid 24-hour times")

        return f"{parsed_hour:02d}:{parsed_minute:02d}"


class DeliveryShipmentRouteItem(BaseModel):
    shipment_id: str = Field(..., min_length=1)
    tracking_number: str | None = None
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    delivery_date: date
    preferred_slot: SlotValue | None = None
    predicted_slot: SlotValue | None = None
    address_label: str | None = None

    @field_validator("preferred_slot", "predicted_slot", mode="before")
    @classmethod
    def normalize_slot_values(cls, value: str | None) -> str | None:
        return _normalize_slot_value(value)


class OptimizeBeatRouteRequest(BaseModel):
    office: OfficeLocation
    beat: BeatVehicleInfo
    shipments: list[DeliveryShipmentRouteItem]
    timezone: str = "Asia/Kolkata"
    consider_traffic: bool = True
    populate_polylines: bool = True


class RouteStop(BaseModel):
    seq: int
    stop_type: Literal["start", "delivery", "end"]
    shipment_id: str | None = None
    tracking_number: str | None = None
    lat: float
    lng: float
    eta: str | None = None
    window_start: str | None = None
    window_end: str | None = None
    slot: SlotValue | None = None
    google_shipment_label: str | None = None


class RouteMetrics(BaseModel):
    distance_m: int | None = None
    duration_s: int | None = None
    performed_shipments: int = 0
    skipped_shipments: int = 0


class BeatRouteResponse(BaseModel):
    office_id: str
    office_name: str | None = None
    beat_id: str
    beat_code: str
    assigned_postman_id: str | None = None
    vehicle_label: str
    timezone: str
    polyline: str | None = None
    stops: list[RouteStop]
    metrics: RouteMetrics
    raw_response: dict


class BeatBinding(BaseModel):
    cluster_id: int = Field(..., ge=0)
    beat_id: str | None = None
    beat_code: str | None = None
    assigned_postman_id: str | None = None
    vehicle_label: str | None = None


class GeneratedBeatRoute(BaseModel):
    cluster_id: int
    beat_key: str
    route: BeatRouteResponse


class PlanRoutesRequest(BaseModel):
    office: OfficeLocation
    shipments: list[DeliveryShipmentRouteItem]
    routing_config: RoutingConfig = Field(default_factory=RoutingConfig)
    beat_bindings: list[BeatBinding] = Field(default_factory=list)
    timezone: str = "Asia/Kolkata"
    consider_traffic: bool = True
    populate_polylines: bool = True


class PlanRoutesResponse(BaseModel):
    office_id: str
    assigned_parcels: list[AssignedParcel]
    beat_summaries: list[BeatSummary]
    beat_routes: list[GeneratedBeatRoute]
