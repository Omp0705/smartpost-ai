from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Any

import joblib
import pandas as pd

from .artifacts import DATASET_FILE, ENCODER_FILE, MODEL_FILE
from .constants import FEATURE_COLUMNS, SLOTS


@dataclass(frozen=True)
class SlotPrediction:
    slot: str
    probability: float


class TimeSlotPredictionService:
    model_version = "v7"

    def __init__(self) -> None:
        self._model = joblib.load(MODEL_FILE)
        self._encoders = joblib.load(ENCODER_FILE)
        self._history = pd.read_csv(DATASET_FILE)
        self._history["booking_date"] = pd.to_datetime(self._history["booking_date"])
        self._history["delivery_date"] = pd.to_datetime(self._history["delivery_date"])
        self._history["candidate_slot"] = self._history["final_attempt_slot"]

    def predict_slots(
        self,
        *,
        customer_id: str,
        area: str,
        pin_code_cluster: str,
        address_type: str,
        initial_sender_slot: str,
        booking_date: date,
        delivery_date: date,
        previous_failed_attempts: int,
        attempt_number: int = 1,
        candidate_slots: list[str] | None = None,
    ) -> list[SlotPrediction]:
        slots = candidate_slots or SLOTS
        rankings: list[SlotPrediction] = []

        for slot in slots:
            features = self._build_slot_features(
                customer_id=customer_id,
                area=area,
                pin_code_cluster=pin_code_cluster,
                address_type=address_type,
                initial_sender_slot=initial_sender_slot,
                candidate_slot=slot,
                booking_date=booking_date,
                delivery_date=delivery_date,
                previous_failed_attempts=previous_failed_attempts,
                attempt_number=attempt_number,
            )
            probability = float(self._model.predict_proba(features)[0][1])
            rankings.append(SlotPrediction(slot=slot, probability=probability))

        return sorted(rankings, key=lambda item: item.probability, reverse=True)

    def _build_slot_features(
        self,
        *,
        customer_id: str,
        area: str,
        pin_code_cluster: str,
        address_type: str,
        initial_sender_slot: str,
        candidate_slot: str,
        booking_date: date,
        delivery_date: date,
        previous_failed_attempts: int,
        attempt_number: int,
    ) -> pd.DataFrame:
        booking_dt = pd.Timestamp(booking_date)
        delivery_dt = pd.Timestamp(delivery_date)
        prior = self._history[self._history["delivery_date"] < delivery_dt].copy()

        global_rate = float(prior["success"].mean()) if not prior.empty else 0.70

        customer_count, customer_rate = self._rate_and_count(
            prior, prior["customer_id"] == customer_id
        )
        if customer_rate is None:
            customer_rate = global_rate

        customer_slot_count, customer_slot_rate = self._rate_and_count(
            prior,
            (prior["customer_id"] == customer_id) & (prior["candidate_slot"] == candidate_slot),
        )
        if customer_slot_rate is None:
            customer_slot_rate = customer_rate

        if customer_count == 0:
            customer_change_rate = 0.0
        else:
            customer_change_rate = float(
                prior.loc[
                    prior["customer_id"] == customer_id,
                    "recipient_changed_slot_flag",
                ].mean()
            )

        area_slot_count, area_slot_rate = self._rate_and_count(
            prior,
            (prior["area"] == area) & (prior["candidate_slot"] == candidate_slot),
        )
        global_slot_count, global_slot_rate = self._rate_and_count(
            prior,
            prior["candidate_slot"] == candidate_slot,
        )
        if global_slot_rate is None:
            global_slot_rate = global_rate
        if area_slot_rate is None:
            area_slot_rate = global_slot_rate

        address_slot_count, address_slot_rate = self._rate_and_count(
            prior,
            (prior["address_type"] == address_type) & (prior["candidate_slot"] == candidate_slot),
        )
        if address_slot_rate is None:
            address_slot_rate = global_slot_rate

        pin_slot_count, pin_slot_rate = self._rate_and_count(
            prior,
            (prior["pin_code_cluster"].astype(str) == str(pin_code_cluster))
            & (prior["candidate_slot"] == candidate_slot),
        )
        if pin_slot_rate is None:
            pin_slot_rate = area_slot_rate

        row = {
            "area_encoded": self._safe_encode("area", area),
            "pin_code_cluster_encoded": self._safe_encode("pin_code_cluster", pin_code_cluster),
            "address_type_encoded": self._safe_encode("address_type", address_type),
            "initial_sender_slot_encoded": self._safe_encode("initial_sender_slot", initial_sender_slot),
            "candidate_slot_encoded": self._safe_encode("candidate_slot", candidate_slot),
            "day_of_week": delivery_dt.weekday(),
            "week_of_month": ((delivery_dt.day - 1) // 7) + 1,
            "is_weekend": int(delivery_dt.weekday() >= 5),
            "attempt_number": attempt_number,
            "previous_failed_attempts": previous_failed_attempts,
            "days_from_booking_to_delivery": int((delivery_dt - booking_dt).days),
            "slot_is_initial_sender_choice": int(candidate_slot == initial_sender_slot),
            "customer_prev_deliveries": customer_count,
            "customer_prev_success_rate": customer_rate,
            "customer_prev_slot_deliveries": customer_slot_count,
            "customer_prev_slot_success_rate": customer_slot_rate,
            "customer_prev_change_rate": customer_change_rate,
            "area_prev_slot_deliveries": area_slot_count,
            "area_prev_slot_success_rate": area_slot_rate,
            "address_prev_slot_deliveries": address_slot_count,
            "address_prev_slot_success_rate": address_slot_rate,
            "pin_prev_slot_deliveries": pin_slot_count,
            "pin_prev_slot_success_rate": pin_slot_rate,
            "global_prev_slot_deliveries": global_slot_count,
            "global_prev_slot_success_rate": global_slot_rate,
            "customer_slot_lift": customer_slot_rate - customer_rate,
            "area_slot_lift": area_slot_rate - global_slot_rate,
            "address_slot_lift": address_slot_rate - global_slot_rate,
            "pin_slot_lift": pin_slot_rate - area_slot_rate,
            "cold_start_customer_flag": int(customer_count < 3),
        }

        return pd.DataFrame([row])[FEATURE_COLUMNS]

    def _safe_encode(self, column: str, value: Any) -> int:
        encoder = self._encoders[column]
        normalized = str(value)
        fallback = encoder.classes_[0]
        if normalized not in encoder.classes_:
            normalized = fallback
        return int(encoder.transform([normalized])[0])

    @staticmethod
    def _rate_and_count(df: pd.DataFrame, mask: pd.Series) -> tuple[int, float | None]:
        subset = df.loc[mask]
        count = len(subset)
        if count == 0:
            return 0, None
        return count, float(subset["success"].mean())


@lru_cache(maxsize=1)
def get_time_slot_prediction_service() -> TimeSlotPredictionService:
    return TimeSlotPredictionService()
