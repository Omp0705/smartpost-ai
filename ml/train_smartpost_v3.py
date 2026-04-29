# best model till now lets see if we can tweek more in v4...

import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, roc_auc_score
import joblib
import numpy as np

# ==========================================
# 1️⃣ LOAD DATA
# ==========================================
df = pd.read_csv("delivery_history_v3.csv")

area_encoder = LabelEncoder()
df["area_encoded"] = area_encoder.fit_transform(df["area"])

# ==========================================
# 2️⃣ STRICT TRAIN-TEST SPLIT
# ==========================================
X = df[["user_id", "area_encoded", "slot_id", "day_of_week"]]
y = df["success"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# ==========================================
# 3️⃣ FEATURE ENGINEERING (LEAKAGE SAFE)
# ==========================================
def engineer_features(X_data, y_data=None, is_training=True, ref_stats=None):
    
    df_temp = X_data.copy()

    if is_training:
        df_temp["success"] = y_data

        # -----------------------------
        # USER AGGREGATES
        # -----------------------------
        user_total = df_temp.groupby("user_id")["success"] \
            .count().reset_index(name="user_total_deliveries")

        user_success = df_temp.groupby("user_id")["success"] \
            .mean().reset_index(name="user_success_rate")

        user_slot = df_temp.groupby(["user_id", "slot_id"])["success"] \
            .mean().reset_index(name="user_slot_success_rate")

        # -----------------------------
        # AREA-SLOT AGGREGATE
        # -----------------------------
        area_slot = df_temp.groupby(["area_encoded", "slot_id"])["success"] \
            .mean().reset_index(name="area_slot_success_rate")

        # -----------------------------
        # USER MOST USED SLOT
        # -----------------------------
        slot_counts = df_temp.groupby(["user_id", "slot_id"]) \
            .size().reset_index(name="count")

        slot_counts = slot_counts.sort_values(
            ["user_id", "count"],
            ascending=[True, False]
        )

        user_most_used = slot_counts.drop_duplicates("user_id") \
            [["user_id", "slot_id"]]

        user_most_used.columns = ["user_id", "user_most_used_slot"]

        # -----------------------------
        # PREFERENCE STRENGTH
        # -----------------------------
        pref_strength = slot_counts.groupby("user_id")["count"] \
            .max().reset_index(name="max_slot_count")

        total_counts = df_temp.groupby("user_id") \
            .size().reset_index(name="total_count")

        pref_strength = pref_strength.merge(total_counts, on="user_id")
        pref_strength["preference_strength"] = \
            pref_strength["max_slot_count"] / pref_strength["total_count"]

        pref_strength = pref_strength[["user_id", "preference_strength"]]

        global_rate = df_temp["success"].mean()

        ref_stats = {
            "user_total": user_total,
            "user_success": user_success,
            "user_slot": user_slot,
            "area_slot": area_slot,
            "user_most_used": user_most_used,
            "pref_strength": pref_strength,
            "global_rate": global_rate
        }

    # ==========================================
    # MERGE FEATURES
    # ==========================================
    df_engineered = df_temp.merge(ref_stats["user_total"], on="user_id", how="left")
    df_engineered = df_engineered.merge(ref_stats["user_success"], on="user_id", how="left")
    df_engineered = df_engineered.merge(ref_stats["user_slot"], on=["user_id", "slot_id"], how="left")
    df_engineered = df_engineered.merge(ref_stats["area_slot"], on=["area_encoded", "slot_id"], how="left")
    df_engineered = df_engineered.merge(ref_stats["user_most_used"], on="user_id", how="left")
    df_engineered = df_engineered.merge(ref_stats["pref_strength"], on="user_id", how="left")

    # ==========================================
    # HANDLE COLD START
    # ==========================================
    df_engineered["user_success_rate"] = \
        df_engineered["user_success_rate"].fillna(ref_stats["global_rate"])

    df_engineered["user_slot_success_rate"] = \
        df_engineered["user_slot_success_rate"].fillna(
            df_engineered["user_success_rate"]
        )

    df_engineered["area_slot_success_rate"] = \
        df_engineered["area_slot_success_rate"].fillna(ref_stats["global_rate"])

    df_engineered["user_total_deliveries"] = \
        df_engineered["user_total_deliveries"].fillna(0)

    df_engineered["preference_strength"] = \
        df_engineered["preference_strength"].fillna(0)

    # ==========================================
    # STRONG BEHAVIORAL SIGNALS
    # ==========================================
    df_engineered["slot_preference_signal"] = \
        df_engineered["user_slot_success_rate"] - \
        df_engineered["user_success_rate"]

    df_engineered["is_preferred_slot"] = (
        df_engineered["slot_id"] ==
        df_engineered["user_most_used_slot"]
    ).astype(int)

    # Drop non-numeric helpers
    df_engineered = df_engineered.drop(
        columns=["user_id", "user_most_used_slot", "success"],
        errors="ignore"
    )

    return df_engineered, ref_stats


# ==========================================
# APPLY PIPELINE
# ==========================================
X_train_clean, saved_stats = engineer_features(
    X_train, y_train, is_training=True
)

X_test_clean, _ = engineer_features(
    X_test, is_training=False, ref_stats=saved_stats
)

# ==========================================
# 4️⃣ TRAIN MODEL
# ==========================================
model = xgb.XGBClassifier(
    objective="binary:logistic",
    n_estimators=500,
    learning_rate=0.03,
    max_depth=6,
    subsample=0.9,
    colsample_bytree=0.9,
    random_state=42
)

model.fit(X_train_clean, y_train)

# ==========================================
# 5️⃣ EVALUATION
# ==========================================
y_pred = model.predict(X_test_clean)
y_prob = model.predict_proba(X_test_clean)[:, 1]

print("\n✅ Final Model Evaluation:")
print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
print(f"AUC:      {roc_auc_score(y_test, y_prob):.4f}")

# ==========================================
# 6️⃣ SAVE ARTIFACTS
# ==========================================
joblib.dump(model, "smartpost_xgboost_v3.pkl")
joblib.dump(area_encoder, "smartpost_area_encoder.pkl")
joblib.dump(saved_stats, "smartpost_feature_reference.pkl")

print("✅ Model & feature references saved successfully.")