import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from .artifacts import DATASET_FILE
from .constants import SLOTS


NUM_CUSTOMERS = 850
MONTHS_OF_HISTORY = 6
TARGET_ROWS = 72000
RANDOM_SEED = 42

AREAS = {
    "Andheri": {"profile": "residential", "pin_code_cluster": "400053"},
    "Bandra": {"profile": "mixed", "pin_code_cluster": "400050"},
    "Lower Parel": {"profile": "commercial", "pin_code_cluster": "400013"},
    "Dadar": {"profile": "mixed", "pin_code_cluster": "400028"},
    "Powai": {"profile": "residential", "pin_code_cluster": "400076"},
    "Nehru Place": {"profile": "commercial", "pin_code_cluster": "110019"},
    "Karol Bagh": {"profile": "mixed", "pin_code_cluster": "110005"},
    "Salt Lake": {"profile": "commercial", "pin_code_cluster": "700091"},
}

AREA_SLOT_LIFT = {
    "residential": {"10_12": -0.12, "12_02": -0.03, "02_04": 0.09, "04_06": 0.15},
    "commercial": {"10_12": 0.13, "12_02": 0.09, "02_04": -0.02, "04_06": -0.14},
    "mixed": {"10_12": -0.01, "12_02": 0.08, "02_04": 0.05, "04_06": 0.02},
}

ADDRESS_SLOT_LIFT = {
    "HOME": {"10_12": -0.10, "12_02": -0.02, "02_04": 0.08, "04_06": 0.14},
    "OFFICE": {"10_12": 0.14, "12_02": 0.10, "02_04": -0.01, "04_06": -0.16},
    "SHOP": {"10_12": 0.07, "12_02": 0.06, "02_04": 0.01, "04_06": -0.05},
}

FLEXIBILITY_EFFECT = {
    "strict": {"match": 0.24, "mismatch": -0.19},
    "moderate": {"match": 0.14, "mismatch": -0.08},
    "flexible": {"match": 0.08, "mismatch": -0.03},
}

SENDER_ACCURACY_BY_PROFILE = {
    "residential": (0.38, 0.72),
    "commercial": (0.45, 0.78),
    "mixed": (0.40, 0.75),
}


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)


def weighted_choice(options):
    labels, weights = zip(*options)
    return random.choices(labels, weights=weights, k=1)[0]


def choose_preferred_slot(address_type: str, area_profile: str) -> str:
    if address_type == "HOME":
        if area_profile == "residential":
            weights = [0.10, 0.18, 0.31, 0.41]
        elif area_profile == "commercial":
            weights = [0.16, 0.18, 0.29, 0.37]
        else:
            weights = [0.14, 0.21, 0.31, 0.34]
    else:
        if area_profile == "commercial":
            weights = [0.34, 0.31, 0.22, 0.13]
        elif area_profile == "residential":
            weights = [0.24, 0.30, 0.28, 0.18]
        else:
            weights = [0.27, 0.31, 0.24, 0.18]
    return random.choices(SLOTS, weights=weights, k=1)[0]


def generate_customers(num_customers: int):
    customers = []
    for customer_number in range(1, num_customers + 1):
        area = random.choice(list(AREAS.keys()))
        area_profile = AREAS[area]["profile"]

        address_pattern = weighted_choice([
            ("mostly_home", 0.46),
            ("mostly_office", 0.34),
            ("mixed", 0.20),
        ])
        flexibility = weighted_choice([
            ("strict", 0.33),
            ("moderate", 0.44),
            ("flexible", 0.23),
        ])

        sender_min, sender_max = SENDER_ACCURACY_BY_PROFILE[area_profile]
        sender_accuracy = random.uniform(sender_min, sender_max)
        reschedule_tendency = random.uniform(0.08, 0.42)

        customers.append({
            "customer_id": f"CUST{customer_number:04d}",
            "area": area,
            "pin_code_cluster": AREAS[area]["pin_code_cluster"],
            "area_profile": area_profile,
            "address_pattern": address_pattern,
            "availability_flexibility": flexibility,
            "sender_accuracy": sender_accuracy,
            "reschedule_tendency": reschedule_tendency,
            "customer_preferred_home_slot": choose_preferred_slot("HOME", area_profile),
            "customer_preferred_office_slot": choose_preferred_slot("OFFICE", area_profile),
            "history_count": 0,
        })
    return customers


def sample_address_type(customer):
    if customer["address_pattern"] == "mostly_home":
        return weighted_choice([("HOME", 0.74), ("OFFICE", 0.14), ("SHOP", 0.12)])
    if customer["address_pattern"] == "mostly_office":
        return weighted_choice([("OFFICE", 0.68), ("HOME", 0.18), ("SHOP", 0.14)])
    return weighted_choice([("HOME", 0.40), ("OFFICE", 0.38), ("SHOP", 0.22)])


def preferred_slot_for(customer, address_type: str) -> str:
    if address_type == "OFFICE":
        return customer["customer_preferred_office_slot"]
    if address_type == "SHOP":
        office_slot = customer["customer_preferred_office_slot"]
        return office_slot if random.random() < 0.60 else customer["customer_preferred_home_slot"]
    return customer["customer_preferred_home_slot"]


def sender_selects_slot(customer, preferred_slot: str, address_type: str, booking_date: datetime) -> str:
    sender_accuracy = customer["sender_accuracy"]
    if address_type == "OFFICE" and booking_date.weekday() < 5:
        sender_accuracy += 0.05
    if random.random() < min(sender_accuracy, 0.90):
        return preferred_slot

    remaining = [slot for slot in SLOTS if slot != preferred_slot]
    if address_type == "HOME":
        weights = [0.20, 0.28, 0.30] if preferred_slot == "04_06" else [0.24, 0.33, 0.43]
    else:
        weights = [0.43, 0.33, 0.24] if preferred_slot == "10_12" else [0.34, 0.38, 0.28]
    return random.choices(remaining, weights=weights[: len(remaining)], k=1)[0]


def maybe_reschedule_slot(customer, initial_slot: str, preferred_slot: str, address_type: str, delivery_date: datetime):
    reschedule_probability = customer["reschedule_tendency"]
    if delivery_date.weekday() >= 5 and address_type == "HOME":
        reschedule_probability += 0.05
    if initial_slot != preferred_slot:
        reschedule_probability += 0.10

    if random.random() >= min(reschedule_probability, 0.70):
        return 0, None, "none"

    if random.random() < 0.72:
        new_slot = preferred_slot
    else:
        alternative_slots = [slot for slot in SLOTS if slot != initial_slot]
        new_slot = random.choice(alternative_slots)

    return 1, new_slot, "recipient"


def compute_success_probability(customer, address_type: str, slot: str, attempt_number: int,
                                previous_failed_attempts: int, day_of_week: int,
                                slot_changed: bool, preferred_slot: str) -> float:
    area_profile = customer["area_profile"]
    flexibility = customer["availability_flexibility"]

    probability = 0.58
    probability += AREA_SLOT_LIFT[area_profile][slot]
    probability += ADDRESS_SLOT_LIFT[address_type][slot]

    slot_effect = FLEXIBILITY_EFFECT[flexibility]
    if slot == preferred_slot:
        probability += slot_effect["match"]
    else:
        probability += slot_effect["mismatch"]

    if address_type == "HOME" and day_of_week >= 5:
        probability += 0.05
    if address_type == "OFFICE" and day_of_week >= 5:
        probability -= 0.16
    if address_type == "SHOP" and slot == "04_06":
        probability -= 0.04

    if slot_changed and slot == preferred_slot:
        probability += 0.07
    elif slot_changed:
        probability -= 0.03

    if attempt_number >= 2:
        probability += 0.05
    if previous_failed_attempts >= 1:
        if slot in {"02_04", "04_06"}:
            probability += 0.04
        else:
            probability -= 0.06

    history_bonus = min(customer["history_count"], 30) / 30.0
    probability += (history_bonus - 0.5) * 0.04

    return float(np.clip(probability, 0.05, 0.95))


def assign_failure_type(address_type: str, slot: str, day_of_week: int) -> str:
    if address_type == "OFFICE" and (day_of_week >= 5 or slot == "04_06"):
        return weighted_choice([
            ("office_closed", 0.58),
            ("recipient_unavailable", 0.22),
            ("address_issue", 0.08),
            ("other", 0.12),
        ])
    if slot in {"10_12", "12_02"} and address_type == "HOME":
        return weighted_choice([
            ("recipient_unavailable", 0.70),
            ("address_issue", 0.12),
            ("other", 0.18),
        ])
    return weighted_choice([
        ("recipient_unavailable", 0.52),
        ("address_issue", 0.18),
        ("other", 0.30),
    ])


def suggest_retry_slot(address_type: str, preferred_slot: str, failed_slot: str) -> str:
    if address_type == "HOME":
        ordered = ["02_04", "04_06", "12_02", "10_12"]
    elif address_type == "OFFICE":
        ordered = ["10_12", "12_02", "02_04", "04_06"]
    else:
        ordered = ["12_02", "02_04", "10_12", "04_06"]

    for candidate in [preferred_slot] + ordered:
        if candidate != failed_slot:
            return candidate
    return preferred_slot


def build_record(consignment_id: str, customer, booking_date: datetime, delivery_date: datetime, address_type: str,
                 initial_sender_slot: str, recipient_changed_slot_flag: int, recipient_selected_slot,
                 final_attempt_slot: str, slot_change_source: str, attempt_number: int,
                 previous_failed_attempts: int, success: int, failure_type: str, delay_minutes: int):
    return {
        "consignment_id": consignment_id,
        "customer_id": customer["customer_id"],
        "booking_date": booking_date.date().isoformat(),
        "delivery_date": delivery_date.date().isoformat(),
        "area": customer["area"],
        "pin_code_cluster": customer["pin_code_cluster"],
        "address_type": address_type,
        "initial_sender_slot": initial_sender_slot,
        "recipient_changed_slot_flag": recipient_changed_slot_flag,
        "recipient_selected_slot": recipient_selected_slot or "NA",
        "final_attempt_slot": final_attempt_slot,
        "slot_change_source": slot_change_source,
        "day_of_week": delivery_date.weekday(),
        "week_of_month": ((delivery_date.day - 1) // 7) + 1,
        "is_weekend": int(delivery_date.weekday() >= 5),
        "attempt_number": attempt_number,
        "previous_failed_attempts": previous_failed_attempts,
        "customer_history_count": customer["history_count"],
        "success": success,
        "failure_type": failure_type,
        "delay_minutes": delay_minutes,
        "customer_preferred_home_slot": customer["customer_preferred_home_slot"],
        "customer_preferred_office_slot": customer["customer_preferred_office_slot"],
        "availability_flexibility": customer["availability_flexibility"],
        "reschedule_tendency": round(customer["reschedule_tendency"], 4),
    }


def generate_dataset() -> None:
    set_seed(RANDOM_SEED)
    customers = generate_customers(NUM_CUSTOMERS)
    start_date = datetime.now() - timedelta(days=MONTHS_OF_HISTORY * 30)

    records = []
    consignment_sequence = 1

    while len(records) < TARGET_ROWS:
        customer = random.choice(customers)
        customer["history_count"] += 1

        booking_gap = random.randint(0, MONTHS_OF_HISTORY * 30 - 3)
        booking_date = start_date + timedelta(days=booking_gap)
        delivery_date = booking_date + timedelta(days=random.randint(1, 4))

        address_type = sample_address_type(customer)
        preferred_slot = preferred_slot_for(customer, address_type)
        initial_sender_slot = sender_selects_slot(customer, preferred_slot, address_type, booking_date)
        changed_flag, recipient_slot, slot_change_source = maybe_reschedule_slot(
            customer,
            initial_sender_slot,
            preferred_slot,
            address_type,
            delivery_date,
        )
        final_slot = recipient_slot if changed_flag else initial_sender_slot

        consignment_id = f"CN{consignment_sequence:07d}"
        consignment_sequence += 1

        attempt_number = 1
        previous_failed_attempts = 0
        success_probability = compute_success_probability(
            customer,
            address_type,
            final_slot,
            attempt_number,
            previous_failed_attempts,
            delivery_date.weekday(),
            bool(changed_flag),
            preferred_slot,
        )
        success = int(random.random() < success_probability)
        failure_type = "none" if success else assign_failure_type(address_type, final_slot, delivery_date.weekday())
        delay_minutes = random.randint(0, 12) if success else random.randint(18, 55)

        records.append(build_record(
            consignment_id,
            customer,
            booking_date,
            delivery_date,
            address_type,
            initial_sender_slot,
            changed_flag,
            recipient_slot,
            final_slot,
            slot_change_source,
            attempt_number,
            previous_failed_attempts,
            success,
            failure_type,
            delay_minutes,
        ))

        if len(records) >= TARGET_ROWS:
            break

        retry_probability = 0.0
        if not success:
            retry_probability = 0.58 if failure_type in {"recipient_unavailable", "office_closed"} else 0.28

        if not success and random.random() < retry_probability:
            retry_date = delivery_date + timedelta(days=random.randint(1, 3))
            retry_slot = suggest_retry_slot(address_type, preferred_slot, final_slot)
            retry_success_probability = compute_success_probability(
                customer,
                address_type,
                retry_slot,
                2,
                1,
                retry_date.weekday(),
                True,
                preferred_slot,
            )
            retry_success = int(random.random() < retry_success_probability)
            retry_failure_type = "none" if retry_success else assign_failure_type(
                address_type,
                retry_slot,
                retry_date.weekday(),
            )
            retry_delay = random.randint(0, 14) if retry_success else random.randint(20, 60)

            records.append(build_record(
                consignment_id,
                customer,
                booking_date,
                retry_date,
                address_type,
                initial_sender_slot,
                changed_flag,
                retry_slot,
                retry_slot,
                "recipient" if retry_slot != initial_sender_slot else slot_change_source,
                2,
                1,
                retry_success,
                retry_failure_type,
                retry_delay,
            ))

    df = pd.DataFrame(records[:TARGET_ROWS])
    df = df.sort_values(["booking_date", "consignment_id", "attempt_number"]).reset_index(drop=True)
    df.to_csv(DATASET_FILE, index=False)

    print(f"Generated {len(df)} rows into {DATASET_FILE}")
    print("Overall success rate:", round(df["success"].mean(), 4))
    print("Recipient changed slot rate:", round(df["recipient_changed_slot_flag"].mean(), 4))
    print("Retry share:", round((df["attempt_number"] > 1).mean(), 4))
    print("\nSuccess by address_type")
    print(df.groupby("address_type")["success"].mean().round(3))
    print("\nSuccess by final_attempt_slot")
    print(df.groupby("final_attempt_slot")["success"].mean().round(3))
    print("\nFailure types")
    print(df["failure_type"].value_counts())


if __name__ == "__main__":
    generate_dataset()
