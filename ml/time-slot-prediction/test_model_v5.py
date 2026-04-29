import pandas as pd
import joblib

print("Loading SmartPost V5 AI Engine...")

# ==========================================
# 1. LOAD THE ARTIFACTS
# ==========================================
try:
    model = joblib.load("smartpost_model_v5.pkl")
    area_encoder = joblib.load("smartpost_area_encoder_v5.pkl")
    address_encoder = joblib.load("smartpost_address_encoder_v5.pkl")
    ref_stats = joblib.load("smartpost_feature_reference_v5.pkl")
    print("✅ Assets loaded successfully.\n")
except Exception as e:
    print(f"❌ Error loading files. Ensure you saved them correctly. {e}")
    exit()

# Extract the memory bank dictionaries
user_success_df = ref_stats["user_success"]
user_slot_df = ref_stats["user_slot"]
GLOBAL_RATE = ref_stats["global_rate"]

def test_prediction(user_id, area, address_type, slot_id, sender_selected_slot, failed_attempts_count, day_of_week):
    print(f"--- Simulating Delivery Request for {user_id} ---")
    
    # ------------------------------------------
    # STEP A: Translate Strings to Math (Encoders)
    # ------------------------------------------
    try:
        area_encoded = area_encoder.transform([area])[0]
    except ValueError:
        area_encoded = 0 # Fallback for unknown area
        
    try:
        address_encoded = address_encoder.transform([address_type])[0]
    except ValueError:
        address_encoded = 0 # Fallback for unknown address

    # ------------------------------------------
    # STEP B: Look up User History (Memory Bank)
    # ------------------------------------------
    # 1. Overall Success Rate
    match_user = user_success_df[user_success_df["user_id"] == user_id]
    if not match_user.empty:
        u_rate = match_user.iloc[0]["user_success_rate"]
        print("Status: 🟢 Existing Customer History Found.")
    else:
        u_rate = GLOBAL_RATE
        print("Status: 🟡 Brand New Customer (Cold Start).")

    # 2. Slot-Specific Success Rate
    match_slot = user_slot_df[(user_slot_df["user_id"] == user_id) & (user_slot_df["slot_id"] == slot_id)]
    if not match_slot.empty:
        u_slot_rate = match_slot.iloc[0]["user_slot_success_rate"]
    else:
        u_slot_rate = u_rate # Fallback to overall rate if they haven't used this slot before

    # ------------------------------------------
    # STEP C: Engineer the Clues
    # ------------------------------------------
    pref_signal = u_slot_rate - u_rate

    # ------------------------------------------
    # STEP D: Build the Final Input Data
    # ------------------------------------------
    # This must perfectly match the columns from your training script
    input_features = pd.DataFrame([{
        "area_encoded": area_encoded,
        "address_encoded": address_encoded,
        "slot_id": slot_id,
        "sender_selected_slot": sender_selected_slot,
        "failed_attempts_count": failed_attempts_count,
        "day_of_week": day_of_week,
        "user_success_rate": u_rate,
        "user_slot_success_rate": u_slot_rate,
        "slot_preference_signal": pref_signal
    }])

    # ------------------------------------------
    # STEP E: Get AI Prediction
    # ------------------------------------------
    probability = model.predict_proba(input_features)[0][1]
    
    print(f"Inputs  -> Area: {area}, Address: {address_type}, Slot: {slot_id}, Failed Attempts: {failed_attempts_count}")
    print(f"Outputs -> Chance of Success: {probability:.1%}\n")
    return probability


def recommend_best_slots(user_id, area, address_type, day_of_week, failed_attempts_count, sender_selected_slot):
    print(f"\n--- Finding Best Slots for {user_id} on Day {day_of_week} ---")
    
    # 1. Translate Strings
    try:
        area_encoded = area_encoder.transform([area])[0]
        address_encoded = address_encoder.transform([address_type])[0]
    except ValueError:
        area_encoded = 0
        address_encoded = 0

    # 2. Get User's Overall History
    match_user = user_success_df[user_success_df["user_id"] == user_id]
    u_rate = match_user.iloc[0]["user_success_rate"] if not match_user.empty else GLOBAL_RATE

    slot_rankings = []

    # 3. THE "WHAT-IF" LOOP (Testing all 6 slots)
    for test_slot in [1, 2, 3, 4, 5, 6]:
        
        # Get history for THIS specific slot
        match_slot = user_slot_df[(user_slot_df["user_id"] == user_id) & (user_slot_df["slot_id"] == test_slot)]
        u_slot_rate = match_slot.iloc[0]["user_slot_success_rate"] if not match_slot.empty else u_rate
        
        pref_signal = u_slot_rate - u_rate

        # Build features for THIS slot
        input_features = pd.DataFrame([{
            "area_encoded": area_encoded,
            "address_encoded": address_encoded,
            "slot_id": test_slot,                     # Testing Slot 1, then 2, etc.
            "sender_selected_slot": sender_selected_slot, 
            "failed_attempts_count": failed_attempts_count,
            "day_of_week": day_of_week,               # The day the user picked
            "user_success_rate": u_rate,
            "user_slot_success_rate": u_slot_rate,
            "slot_preference_signal": pref_signal
        }])

        # Ask the AI
        prob = model.predict_proba(input_features)[0][1]
        
        # Save the result
        slot_rankings.append({
            "slot": test_slot,
            "probability": prob
        })

    # 4. Sort from Highest Probability to Lowest
    ranked_slots = sorted(slot_rankings, key=lambda x: x["probability"], reverse=True)

    print("🏆 Recommended Delivery Slots:")
    for rank, result in enumerate(ranked_slots, start=1):
        print(f"#{rank} Choice: Slot {result['slot']} (Confidence: {result['probability']:.1%})")
        
    return ranked_slots

# Let's test it! We want to deliver on a Tuesday (Day 1) to a HOME address.
# Which slot should the app suggest?
# recommend_best_slots(
#     user_id="CUST005", 
#     area="Andheri", 
#     address_type="HOME", 
#     day_of_week=1, # Tuesday
#     failed_attempts_count=0,
#     sender_selected_slot=0 # Sender hasn't guessed yet
# )
# ==========================================
# RUNNING THE TESTS
# ==========================================

# Test 1: Ideal Scenario
# test_prediction(
#     user_id="CUST005", 
#     area="Andheri", 
#     address_type="HOME", # Assuming HOME was in your dataset
#     slot_id=4, 
#     sender_selected_slot=4, 
#     failed_attempts_count=0, 
#     day_of_week=2
# )

# # Test 2: High Risk Scenario (2nd Attempt on a Weekend)
# recommend_best_slots(
#     user_id="CUST005", 
#     area="Andheri", 
#     address_type="HOME", 
#     sender_selected_slot=0, # Sender guessed wrong
#     failed_attempts_count=1, # Already failed once!
#     day_of_week=6 # Sunday
# )

# Test 3: The Commercial Office Scenario
print("\n--- Simulating Commercial Office Delivery ---")
recommend_best_slots(
    user_id="1",         # Assume this is a different user
    area="Lower Parel",        # A Commercial Hub
    address_type="OFFICE",     # Workplace
    day_of_week=6,             # Tuesday
    failed_attempts_count=0,
    sender_selected_slot=0     # Sender has no preference
)