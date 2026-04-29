import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# ==========================================
# CONFIG
# ==========================================
NUM_USERS = 300
DELIVERIES_PER_USER = 120
SLOTS = [1, 2, 3, 4, 5, 6]

AREAS = {
    "Andheri": "residential",
    "Bandra": "mixed",
    "Lower Parel": "commercial",
    "Dadar": "residential",
    "Powai": "residential"
}

random.seed(42)
np.random.seed(42)


# ==========================================
# AREA LOGIC
# ==========================================
def get_area_slot_probability(area_type, slot):

    if area_type == "residential":
        if slot in [4, 5]:
            return 0.88
        elif slot == 1:
            return 0.35
        else:
            return 0.65

    elif area_type == "commercial":
        if slot in [1, 2]:
            return 0.90
        elif slot in [5, 6]:
            return 0.25
        else:
            return 0.60

    else:  # mixed
        if slot in [2, 4]:
            return 0.80
        else:
            return 0.60


# ==========================================
# USER GENERATION
# ==========================================
users = []

for user_id in range(1, NUM_USERS + 1):

    area = random.choice(list(AREAS.keys()))
    preferred_slot = random.choice(SLOTS)

    behavior_type = random.choice([
        "strict",
        "moderate",
        "flexible"
    ])

    # Sender reliability (how good sender guesses slot)
    sender_accuracy = random.uniform(0.4, 0.9)

    users.append({
        "user_id": f"CUST{user_id:03d}",
        "area": area,
        "preferred_slot": preferred_slot,
        "behavior_type": behavior_type,
        "sender_accuracy": sender_accuracy
    })


# ==========================================
# DELIVERY GENERATION
# ==========================================
records = []
start_date = datetime.now() - timedelta(days=180)

for user in users:

    area = user["area"]
    area_type = AREAS[area]
    preferred_slot = user["preferred_slot"]
    behavior_type = user["behavior_type"]
    sender_accuracy = user["sender_accuracy"]

    delivery_date = start_date

    for _ in range(DELIVERIES_PER_USER):

        delivery_date += timedelta(days=random.randint(1, 3))

        address_type = random.choice(["HOME", "OFFICE"])

        # Sender selects slot
        if random.random() < sender_accuracy:
            sender_selected_slot = preferred_slot
        else:
            sender_selected_slot = random.choice(SLOTS)

        actual_slot = sender_selected_slot

        failed_attempts = random.choice([0, 0, 0, 1])  # Mostly first attempt

        day_of_week = delivery_date.weekday()

        base_prob = get_area_slot_probability(area_type, actual_slot)

        # Address-type effect
        if address_type == "OFFICE":
            if actual_slot in [1, 2]:
                base_prob += 0.15
            elif actual_slot in [5, 6]:
                base_prob -= 0.25
        else:  # HOME
            if actual_slot in [4, 5, 6]:
                base_prob += 0.15
            elif actual_slot in [1, 2]:
                base_prob -= 0.20

        # User preference behavior
        if behavior_type == "strict":
            if actual_slot == preferred_slot:
                base_prob += 0.35
            else:
                base_prob -= 0.25
        elif behavior_type == "moderate":
            if actual_slot == preferred_slot:
                base_prob += 0.20
            else:
                base_prob -= 0.05

        # Failed attempt logic
        if failed_attempts >= 1:
            if actual_slot in [1, 2]:
                base_prob -= 0.20
            if actual_slot in [5, 6]:
                base_prob += 0.15

        base_prob = max(min(base_prob, 0.95), 0.05)

        success = 1 if random.random() < base_prob else 0
        delay = random.randint(0, 10) if success else random.randint(15, 45)

        records.append({
            "user_id": user["user_id"],
            "area": area,
            "address_type": address_type,
            "slot_id": actual_slot,
            "sender_selected_slot": sender_selected_slot,
            "failed_attempts_count": failed_attempts,
            "day_of_week": day_of_week,
            "success": success,
            "delay_minutes": delay
        })

df = pd.DataFrame(records)
df.to_csv("delivery_history_v5.csv", index=False)

print("✅ delivery_history_v5.csv generated")
print("Total records:", len(df))