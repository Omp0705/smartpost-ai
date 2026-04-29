import pandas as pd
import joblib

print("Loading SmartPost AI Engine...")

# 1. Load the exported production assets
try:
    model = joblib.load("smartpost_xgboost_engine.pkl")
    area_encoder = joblib.load("smartpost_area_encoder.pkl")
    user_history = joblib.load("smartpost_user_history.pkl")
    print("✅ Assets loaded successfully.\n")
except FileNotFoundError:
    print("❌ Error: Could not find .pkl files. Ensure you ran the training script first.")
    exit()

# Global fallback rate for brand-new users (Cold Start)
GLOBAL_SUCCESS_RATE = 0.73  

def predict_delivery(user_id, area, slot_id, day_of_week):
    """Simulates the exact process your Spring Boot backend will perform."""
    print(f"--- Processing Request for {user_id} ---")
    
    # Step 1: Encode the Area
    try:
        area_encoded = area_encoder.transform([area])[0]
    except ValueError:
        print(f"Error: Unknown area '{area}'. Falling back to default.")
        area_encoded = 0

    # Step 2: Look up User History (The Memory Bank)
    user_stats = user_history.get(user_id)

    if user_stats:
        # KNOWN USER: Extract their actual track record
        print("Status: 🟢 Existing Customer Found. Loading history...")
        total_deliveries = user_stats["user_total_deliveries"]
        success_rate = user_stats["user_success_rate"]
        
        # Since we didn't save slot-specific stats in the basic dict, 
        # we assume their slot success mirrors their overall success for now.
        slot_success_rate = success_rate
    else:
        # COLD START: Brand new user with no history
        print("Status: 🟡 New Customer Detected. Initiating Cold Start Protocol...")
        total_deliveries = 0
        success_rate = GLOBAL_SUCCESS_RATE
        slot_success_rate = GLOBAL_SUCCESS_RATE

    # Step 3: Calculate the Preference Signal
    preference_signal = slot_success_rate - success_rate

    # Step 4: Construct the exact DataFrame the XGBoost model expects
    input_features = pd.DataFrame([{
        "area_encoded": area_encoded,
        "slot_id": slot_id,
        "day_of_week": day_of_week,
        "user_total_deliveries": total_deliveries,
        "user_success_rate": success_rate,
        "user_slot_success_rate": slot_success_rate,
        "slot_preference_signal": preference_signal
    }])

    # Step 5: Get Prediction
    probability = model.predict_proba(input_features)[0][1]
    is_success = model.predict(input_features)[0]
    
    status_text = "SUCCESS" if is_success == 1 else "FAIL"
    print(f"Prediction: {status_text} (Probability: {probability:.1%})\n")
    
    return probability

# ==========================================
# RUNNING THE TESTS
# ==========================================
def suggest_best_slots(user_id, area, day_of_week):
    """
    Evaluates all 6 time slots for a given user and day, 
    and returns a ranked list of the best slots.
    """
    print(f"--- Generating Slot Recommendations for {user_id} on Day {day_of_week} ---")
    
    # 1. Encode Area (Same as before)
    try:
        area_encoded = area_encoder.transform([area])[0]
    except ValueError:
        area_encoded = 0

    # 2. Get User History
    user_stats = user_history.get(user_id)
    if user_stats:
        total_deliveries = user_stats["user_total_deliveries"]
        success_rate = user_stats["user_success_rate"]
    else:
        total_deliveries = 0
        success_rate = GLOBAL_SUCCESS_RATE

    slot_predictions = []

    # 3. THE "WHAT-IF" LOOP: Test every single slot (1 through 6)
    for slot_id in [1, 2, 3, 4, 5, 6]:
        
        # In a full production DB, your Spring Boot backend would look up 
        # the user's specific success rate for this exact slot_id.
        # For this test, we use their overall success rate.
        slot_success_rate = success_rate 
        preference_signal = slot_success_rate - success_rate
        
        # Build the exact feature row for THIS specific slot
        input_features = pd.DataFrame([{
            "area_encoded": area_encoded,
            "slot_id": slot_id,
            "day_of_week": day_of_week,
            "user_total_deliveries": total_deliveries,
            "user_success_rate": success_rate,
            "user_slot_success_rate": slot_success_rate,
            "slot_preference_signal": preference_signal
        }])
        
        # Get the AI's confidence percentage that this slot will succeed
        probability = model.predict_proba(input_features)[0][1]
        
        slot_predictions.append({
            "slot_id": slot_id,
            "probability": probability
        })

    # 4. Rank the slots from Highest Probability to Lowest
    ranked_slots = sorted(slot_predictions, key=lambda x: x["probability"], reverse=True)

    # 5. Display the Recommendations
    print("🏆 Top Recommended Slots:")
    for rank, slot in enumerate(ranked_slots, start=1):
        print(f"#{rank}: Slot {slot['slot_id']} (Confidence: {slot['probability']:.1%})")
        
    return ranked_slots

# ==========================================
# TEST THE RECOMMENDER
# ==========================================
# Let's ask the AI to suggest slots for a user in a Commercial area on a Weekday (Monday = 0)
suggest_best_slots(user_id="NEW_CUST_999", area="Lower Parel", day_of_week=0)
suggest_best_slots(
    user_id="CUST001", 
    area="Andheri", 
    day_of_week=2  # Wednesday
)

# Test 2: A Known User in a Bad Slot (Simulating Weekend)
suggest_best_slots(
    user_id="CUST001", 
    area="Andheri", 
    day_of_week=6  # Sunday
)
# Test 1: A Known User in a Good Slot
# Change 'CUST001' to any ID that actually exists in your generated CSV
suggest_best_slots(
    user_id="CUST001", 
    area="Andheri", 
    day_of_week=2  # Wednesday
)

# Test 2: A Known User in a Bad Slot (Simulating Weekend)
predict_delivery(
    user_id="CUST001", 
    area="Andheri", 
    slot_id=1, 
    day_of_week=6  # Sunday
)

# Test 3: The Cold Start Problem (Brand New App Install)
predict_delivery(
    user_id="NEW_CUST_999", 
    area="Lower Parel", 
    slot_id=2, 
    day_of_week=1  # Tuesday
)