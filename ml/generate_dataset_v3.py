# v3 file 

import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# =====================================================
# CONFIG
# =====================================================
NUM_USERS = 300
DELIVERIES_PER_USER = 150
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

# =====================================================
# STRONG AREA-LEVEL LOGIC
# =====================================================
def get_area_slot_probability(area_type, slot):

    if area_type == "residential":
        if slot in [4, 5]:
            return 0.93
        elif slot == 1:
            return 0.30
        elif slot == 6:
            return 0.45
        else:
            return 0.70

    elif area_type == "commercial":
        if slot in [1, 2]:
            return 0.92
        elif slot in [5, 6]:
            return 0.20   # Strongly bad
        else:
            return 0.65

    else:  # mixed
        if slot in [2, 4]:
            return 0.82
        elif slot == 6:
            return 0.40
        else:
            return 0.68


# =====================================================
# GENERATE USERS WITH BEHAVIOR CLUSTERS
# =====================================================
users = []

for user_id in range(1, NUM_USERS + 1):

    area = random.choice(list(AREAS.keys()))
    preferred_slot = random.choice(SLOTS)

    behavior_type = random.choice([
        "strict_preference",
        "moderate_preference",
        "flexible_user"
    ])

    reliability = random.uniform(-0.05, 0.05)

    users.append({
        "user_id": f"CUST{user_id:03d}",
        "area": area,
        "preferred_slot": preferred_slot,
        "behavior_type": behavior_type,
        "reliability": reliability
    })

# =====================================================
# GENERATE DELIVERIES
# =====================================================
records = []
start_date = datetime.now() - timedelta(days=120)

for user in users:

    area = user["area"]
    area_type = AREAS[area]
    preferred_slot = user["preferred_slot"]
    behavior_type = user["behavior_type"]
    reliability = user["reliability"]

    for _ in range(DELIVERIES_PER_USER):

        slot = random.choice(SLOTS)
        delivery_date = start_date + timedelta(days=random.randint(0, 120))
        day_of_week = delivery_date.weekday()

        base_prob = get_area_slot_probability(area_type, slot)

        # =====================================================
        # BEHAVIOR-BASED PREFERENCE LOGIC (STRONG SIGNAL)
        # =====================================================
        if behavior_type == "strict_preference":
            if slot == preferred_slot:
                preference_adjust = 0.35
            else:
                preference_adjust = -0.20

        elif behavior_type == "moderate_preference":
            if slot == preferred_slot:
                preference_adjust = 0.20
            else:
                preference_adjust = -0.05

        else:  # flexible_user
            preference_adjust = 0

        # Weekend penalty
        weekend_penalty = 0.08 if day_of_week in [5, 6] else 0

        # Final probability
        final_prob = base_prob + preference_adjust + reliability - weekend_penalty

        # Clamp
        final_prob = max(min(final_prob, 0.95), 0.05)

        success = 1 if random.random() < final_prob else 0

        if success:
            delay = random.randint(0, 10)
        else:
            delay = random.randint(15, 45)

        records.append({
            "user_id": user["user_id"],
            "area": area,
            "slot_id": slot,
            "day_of_week": day_of_week,
            "success": success,
            "delay_minutes": delay
        })

# =====================================================
# SAVE DATA
# =====================================================
df = pd.DataFrame(records)
df.to_csv("delivery_history_v3.csv", index=False)

print("✅ Structured dataset v3 generated.")
print("Total records:", len(df))
print(df.head())