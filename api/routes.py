import json

from fastapi import APIRouter, HTTPException

from ml.time_slot_prediction.v7 import get_time_slot_prediction_service
from schemas.predict import (
    TimeSlotPredictionRequest,
    TimeSlotPredictionResponse,
)


router = APIRouter()


@router.get("/health", tags=["System"])
async def health_check():
    """Check if the API and model are healthy and loaded."""
    return {"status": "ok"}


@router.post(
    "/time-slot/predict",
    response_model=TimeSlotPredictionResponse,
    tags=["Time Slot Prediction"],
    summary="Rank delivery time slots with the V7 SmartPost model",
)
async def predict_time_slot(request: TimeSlotPredictionRequest) -> TimeSlotPredictionResponse:
    print(
        "POST /api/time-slot/predict request_body="
        + json.dumps(request.model_dump(mode="json")),
        flush=True,
    )
    service = get_time_slot_prediction_service()
    rankings = service.predict_slots(
        customer_id=request.customer_id,
        area=request.area,
        pin_code_cluster=request.pin_code_cluster,
        address_type=request.address_type,
        initial_sender_slot=request.initial_sender_slot,
        booking_date=request.booking_date,
        delivery_date=request.delivery_date,
        previous_failed_attempts=request.previous_failed_attempts,
        attempt_number=request.attempt_number,
        candidate_slots=request.candidate_slots,
    )

    if not rankings:
        raise HTTPException(status_code=400, detail="No candidate slots available for prediction.")

    serialized_rankings = [
        {"slot": item.slot, "probability": item.probability}
        for item in rankings
    ]

    return TimeSlotPredictionResponse(
        model_version=service.model_version,
        recommended_slot=serialized_rankings[0],
        fallback_slot=serialized_rankings[1] if len(serialized_rankings) > 1 else None,
        rankings=serialized_rankings,
    )
