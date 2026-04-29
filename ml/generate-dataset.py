import random
import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta

# ==========================================
# CONFIGURATION & CONSTANTS
# ==========================================
NUM_USERS = 300
DELIVERIES_PER_USER = 50
TOTAL_RECORDS = NUM_USERS * DELIVERIES_PER_USER
SLOTS = [1, 2, 3, 4, 5, 6]

AREAS = {
    "Andheri": "residential",
    "Bandra": "mixed",
    "Lower Parel": "commercial",
    "Dadar": "residential",
    "Powai": "residential"
}

# Initialize Faker with Indian locale and set seeds for reproducibility
fake = Faker('en_IN') 
random.seed(42)
np.random.seed(42)

# ==========================================
# CORE LOGIC
# ==========================================
def get_success_probability(area_type: str, slot: int, day_of_week: int) -> float:
    """Calculates the probability of a successful delivery based on area, time, and day."""
    base_prob = 0.75  # Default fallback

    if area_type == "residential":
        if slot in [4, 5]:
            base_prob = 0.90
        elif slot in [1, 2]:
            base_prob = 0.65
    elif area_type == "commercial":
        if slot in [1, 2]:
            base_prob = 0.88
        elif slot in [5, 6]:
            base_prob = 0.55
    elif area_type == "mixed":
        base_prob = 0.75

    # Weekend penalty (Saturday=5, Sunday=6)
    if day_of_week in [5, 6]:
        base_prob -= 0.05

    # Bound the probability between 40% and 95%
    return max(min(base_prob, 0.95), 0.40)

# ==========================================
# DATA GENERATION
# ==========================================
def generate_delivery_data() -> pd.DataFrame:
    """Generates synthetic delivery records and returns a structured DataFrame."""
    records = []
    start_date = datetime.now() - timedelta(days=120)

    for user_id in range(1, NUM_USERS + 1):
        area = random.choice(list(AREAS.keys()))
        area_type = AREAS[area]

        for _ in range(DELIVERIES_PER_USER):
            slot = random.choice(SLOTS)
            
            # Random delivery date within the last 120 days
            delivery_date = start_date + timedelta(days=random.randint(0, 120))
            day_of_week = delivery_date.weekday()

            # Calculate success
            success_prob = get_success_probability(area_type, slot, day_of_week)
            success = 1 if random.random() < success_prob else 0

            # Assign realistic delays based on success status
            delay = random.randint(0, 10) if success else random.randint(15, 45)

            records.append({
                "user_id": user_id,
                "area": area,
                "slot_id": slot,
                "day_of_week": day_of_week,
                "success": success,
                "delay_minutes": delay
            })

    return pd.DataFrame(records)

# ==========================================
# EXECUTION
# ==========================================
if __name__ == "__main__":
    df = generate_delivery_data()
    
    # Save to CSV
    filename = "delivery_history_15000.csv"
    df.to_csv(filename, index=False)
    
    print("✅ Data generation complete.")
    print(f"Total records saved to {filename}: {len(df)}")
    print("-" * 40)
    print(df.head())