import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, roc_auc_score
import joblib

# =====================================================
# 1️⃣ LOAD DATA
# =====================================================
df = pd.read_csv("delivery_history_v4.csv")
df["delivery_date"] = pd.to_datetime(df["delivery_date"])

area_encoder = LabelEncoder()
df["area_encoded"] = area_encoder.fit_transform(df["area"])

# =====================================================
# 2️⃣ TIME-BASED SPLIT (IMPORTANT FOR RECENCY)
# =====================================================
df = df.sort_values("delivery_date")

X = df[["user_id", "area_encoded", "slot_id", "day_of_week", "delivery_date"]]
y = df["success"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, shuffle=False
)

# =====================================================
# 3️⃣ FEATURE ENGINEERING (LEAKAGE SAFE)
# =====================================================
def engineer_features(data, y_data=None, is_training=True, ref=None):

    df_temp = data.copy()

    # =====================================================
    # TRAINING MODE
    # =====================================================
    if is_training:
        df_temp["success"] = y_data.values
        df_temp = df_temp.sort_values(["user_id", "delivery_date"])

        # USER AGGREGATES
        user_total = (
            df_temp.groupby("user_id")["success"]
            .count()
            .reset_index(name="user_total_deliveries")
        )

        user_success = (
            df_temp.groupby("user_id")["success"]
            .mean()
            .reset_index(name="user_success_rate")
        )

        user_slot = (
            df_temp.groupby(["user_id", "slot_id"])["success"]
            .mean()
            .reset_index(name="user_slot_success_rate")
        )

        area_slot = (
            df_temp.groupby(["area_encoded", "slot_id"])["success"]
            .mean()
            .reset_index(name="area_slot_success_rate")
        )

        # ---- RECENCY CALCULATION (TEMP ONLY) ----
        df_temp["temp_recent"] = (
            df_temp.groupby("user_id")["success"]
            .rolling(window=10, min_periods=1)
            .mean()
            .reset_index(level=0, drop=True)
        )

        recent_user = (
            df_temp.groupby("user_id")["temp_recent"]
            .last()
            .reset_index()
            .rename(columns={"temp_recent": "recent_success_rate"})
        )

        global_rate = df_temp["success"].mean()

        ref = {
            "user_total": user_total,
            "user_success": user_success,
            "user_slot": user_slot,
            "area_slot": area_slot,
            "recent_user": recent_user,
            "global_rate": global_rate,
        }

    # =====================================================
    # MERGE FEATURES (TRAIN & TEST)
    # =====================================================
    df_eng = df_temp.merge(ref["user_total"], on="user_id", how="left")
    df_eng = df_eng.merge(ref["user_success"], on="user_id", how="left")
    df_eng = df_eng.merge(ref["user_slot"], on=["user_id", "slot_id"], how="left")
    df_eng = df_eng.merge(ref["area_slot"], on=["area_encoded", "slot_id"], how="left")
    df_eng = df_eng.merge(ref["recent_user"], on="user_id", how="left")

    # =====================================================
    # COLD START HANDLING
    # =====================================================
    df_eng["user_success_rate"] = df_eng["user_success_rate"].fillna(ref["global_rate"])

    df_eng["user_slot_success_rate"] = df_eng["user_slot_success_rate"].fillna(
        df_eng["user_success_rate"]
    )

    df_eng["area_slot_success_rate"] = df_eng["area_slot_success_rate"].fillna(
        ref["global_rate"]
    )

    df_eng["recent_success_rate"] = df_eng["recent_success_rate"].fillna(
        ref["global_rate"]
    )

    df_eng["user_total_deliveries"] = df_eng["user_total_deliveries"].fillna(0)

    # =====================================================
    # BEHAVIOR SIGNAL
    # =====================================================
    df_eng["slot_preference_signal"] = (
        df_eng["user_slot_success_rate"]
        - df_eng["user_success_rate"]
    )

    # =====================================================
    # DROP UNUSED COLUMNS
    # =====================================================
    df_eng = df_eng.drop(
        columns=["user_id", "delivery_date", "success", "temp_recent"],
        errors="ignore"
    )

    return df_eng, ref


# Apply feature engineering
X_train_clean, ref_stats = engineer_features(
    X_train, y_train, is_training=True
)

X_test_clean, _ = engineer_features(
    X_test, is_training=False, ref=ref_stats
)

# =====================================================
# 4️⃣ TRAIN MODEL
# =====================================================
model = xgb.XGBClassifier(
    objective="binary:logistic",
    n_estimators=600,
    learning_rate=0.03,
    max_depth=6,
    subsample=0.9,
    colsample_bytree=0.9,
    random_state=42,
)

model.fit(X_train_clean, y_train)

# =====================================================
# 5️⃣ EVALUATION
# =====================================================
y_pred = model.predict(X_test_clean)
y_prob = model.predict_proba(X_test_clean)[:, 1]

print("\n✅ Final Model Evaluation:")
print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
print(f"AUC:      {roc_auc_score(y_test, y_prob):.4f}")

# =====================================================
# 6️⃣ SAVE ARTIFACTS
# =====================================================
joblib.dump(model, "smartpost_model_v4.pkl")
joblib.dump(area_encoder, "smartpost_area_encoder_v4.pkl")
joblib.dump(ref_stats, "smartpost_feature_reference_v4.pkl")

print("✅ Model artifacts saved successfully.")