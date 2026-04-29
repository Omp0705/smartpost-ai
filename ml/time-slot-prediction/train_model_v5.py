import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, roc_auc_score
import joblib

# ==========================================
# LOAD
# ==========================================
df = pd.read_csv("delivery_history_v5.csv")

area_encoder = LabelEncoder()
address_encoder = LabelEncoder()

df["area_encoded"] = area_encoder.fit_transform(df["area"])
df["address_encoded"] = address_encoder.fit_transform(df["address_type"])

# ==========================================
# SPLIT
# ==========================================
X = df[[
    "user_id",
    "area_encoded",
    "address_encoded",
    "slot_id",
    "sender_selected_slot",
    "failed_attempts_count",
    "day_of_week"
]]

y = df["success"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# ==========================================
# FEATURE ENGINEERING
# ==========================================
def engineer(data, y_data=None, is_training=True, ref=None):

    df_temp = data.copy()

    if is_training:
        df_temp["success"] = y_data.values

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

        global_rate = df_temp["success"].mean()

        ref = {
            "user_success": user_success,
            "user_slot": user_slot,
            "global_rate": global_rate
        }

    df_eng = df_temp.merge(ref["user_success"], on="user_id", how="left")
    df_eng = df_eng.merge(ref["user_slot"], on=["user_id", "slot_id"], how="left")

    df_eng["user_success_rate"] = df_eng["user_success_rate"].fillna(ref["global_rate"])
    df_eng["user_slot_success_rate"] = df_eng["user_slot_success_rate"].fillna(
        df_eng["user_success_rate"]
    )

    df_eng["slot_preference_signal"] = (
        df_eng["user_slot_success_rate"] -
        df_eng["user_success_rate"]
    )

    df_eng = df_eng.drop(columns=["user_id", "success"], errors="ignore")

    return df_eng, ref


X_train_clean, ref_stats = engineer(X_train, y_train, True)
X_test_clean, _ = engineer(X_test, None, False, ref_stats)

# ==========================================
# MODEL
# ==========================================
model = xgb.XGBClassifier(
    objective="binary:logistic",
    n_estimators=600,
    learning_rate=0.05,
    max_depth=6,
    subsample=0.9,
    colsample_bytree=0.9,
    random_state=42
)

model.fit(X_train_clean, y_train)

y_pred = model.predict(X_test_clean)
y_prob = model.predict_proba(X_test_clean)[:, 1]

print("\n✅ Final Model Evaluation:")
print("Accuracy:", accuracy_score(y_test, y_pred))
print("AUC:", roc_auc_score(y_test, y_prob))
train_pred = model.predict_proba(X_train_clean)[:,1]
print("Train AUC:", roc_auc_score(y_train, train_pred))
# Save the Translators
joblib.dump(area_encoder, "smartpost_area_encoder_v5.pkl")
joblib.dump(address_encoder, "smartpost_address_encoder_v5.pkl")
joblib.dump(ref_stats, "smartpost_feature_reference_v5.pkl")
joblib.dump(model, "smartpost_model_v5.pkl")
print("✅ Model saved.")