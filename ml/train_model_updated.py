import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, roc_auc_score
import joblib
from sklearn.model_selection import GridSearchCV
import numpy as np

# ==========================================
# 1. LOAD & ENCODE
# ==========================================
df = pd.read_csv("delivery_history_15000_v2.csv")

# Encode the text areas into numbers
area_encoder = LabelEncoder()
df["area_encoded"] = area_encoder.fit_transform(df["area"])

# ==========================================
# 2. STRICT TRAIN-TEST SPLIT
# ==========================================
X = df[["user_id", "area_encoded", "slot_id", "day_of_week"]]
y = df["success"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# ==========================================
# 3. FEATURE ENGINEERING PIPELINE
# ==========================================
def engineer_user_features(X_data, y_data=None, is_training=True, reference_stats=None):
    """Engineers user history stats without leaking future data."""
    df_temp = X_data.copy()
    
    if is_training:
        df_temp["success"] = y_data
        
        # Calculate stats
        user_total = df_temp.groupby("user_id")["success"].count().reset_index(name="user_total_deliveries")
        user_success = df_temp.groupby("user_id")["success"].mean().reset_index(name="user_success_rate")
        user_slot = df_temp.groupby(["user_id", "slot_id"])["success"].mean().reset_index(name="user_slot_success_rate")
        
        # Save global fallback for cold starts
        global_rate = df_temp["success"].mean()
        
        # Bundle for the test set later
        reference_stats = {
            "total": user_total,
            "success": user_success,
            "slot": user_slot,
            "global_rate": global_rate
        }
    
    # Merge stats into the dataset
    df_engineered = X_data.merge(reference_stats["total"], on="user_id", how="left")
    df_engineered = df_engineered.merge(reference_stats["success"], on="user_id", how="left")
    df_engineered = df_engineered.merge(reference_stats["slot"], on=["user_id", "slot_id"], how="left")
    
    # Handle Cold Starts (NaNs)
    df_engineered["user_slot_success_rate"] = df_engineered["user_slot_success_rate"].fillna(df_engineered["user_success_rate"])
    df_engineered["user_success_rate"] = df_engineered["user_success_rate"].fillna(reference_stats["global_rate"])
    df_engineered["user_slot_success_rate"] = df_engineered["user_slot_success_rate"].fillna(reference_stats["global_rate"])
    df_engineered["user_total_deliveries"] = df_engineered["user_total_deliveries"].fillna(0)
    
    # The "Secret Clue" Feature: Highlights if they perform unusually well in this specific slot
    df_engineered["slot_preference_signal"] = df_engineered["user_slot_success_rate"] - df_engineered["user_success_rate"]
    
    # Drop the string ID before it hits the math model
    df_engineered = df_engineered.drop(columns=["user_id"])
    
    return df_engineered, reference_stats

# Execute Pipeline
X_train_clean, saved_stats = engineer_user_features(X_train, y_train, is_training=True)
X_test_clean, _ = engineer_user_features(X_test, is_training=False, reference_stats=saved_stats)


# optimization:

print("⚙️ Initiating Advanced Model Optimization...")

# 1. Calculate the exact class imbalance ratio for scale_pos_weight
# Ratio = Count of Failures (0) / Count of Successes (1)
failures_count = len(y_train[y_train == 0])
success_count = len(y_train[y_train == 1])
imbalance_ratio = failures_count / success_count

# 2. Define the exact grid of parameters to test
param_grid = {
    'max_depth': [4, 6, 8],
    'learning_rate': [0.01, 0.05, 0.1],
    'n_estimators': [200, 300, 400]
}

# 3. Initialize the base model with the imbalance ratio
base_model = xgb.XGBClassifier(
    objective="binary:logistic",
    scale_pos_weight=imbalance_ratio,
    random_state=42
)

# 4. Run GridSearchCV with 5-Fold Cross Validation
print("🔍 Running Grid Search (This might take a minute or two)...")
grid_search = GridSearchCV(
    estimator=base_model, 
    param_grid=param_grid, 
    scoring='roc_auc', # We tell it to optimize for AUC, not just Accuracy
    cv=5,              # 5-Fold Cross Validation
    verbose=1,
    n_jobs=-1          # Uses all your CPU cores to train faster
)

# Train all combinations and find the best one
grid_search.fit(X_train_clean, y_train)

# Extract the absolute best model
model = grid_search.best_estimator_

print("\n🏆 Optimization Complete!")
print(f"Best Parameters Found: {grid_search.best_params_}")

# Now you evaluate this optimized model on your X_test_clean exactly like before
# ------------------
# ==========================================
# 4. TRAIN THE ENGINE
# ==========================================
model = xgb.XGBClassifier(
    objective="binary:logistic",
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    random_state=42
)

model.fit(X_train_clean, y_train)

# ==========================================
# 5. EVALUATE & EXPORT
# ==========================================
y_pred = model.predict(X_test_clean)
y_prob = model.predict_proba(X_test_clean)[:, 1]

print("✅ Final Model Evaluation:")
print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
print(f"AUC:      {roc_auc_score(y_test, y_prob):.4f}")

# Save the AI Brain
joblib.dump(model, "smartpost_xgboost_engine.pkl")
joblib.dump(area_encoder, "smartpost_area_encoder.pkl")

# Save the Dictionary with string keys (CUST001, CUST002) for the Java Backend
user_export_df = saved_stats["success"].merge(saved_stats["total"], on="user_id")
joblib.dump(user_export_df.set_index("user_id").to_dict("index"), "smartpost_user_history.pkl")

print("✅ All production assets saved.")