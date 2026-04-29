# in this customer behaviour is taken into account
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, roc_auc_score
import joblib

# ------------------------------------
# 1. Load Dataset & Encode
# ------------------------------------
df = pd.read_csv("delivery_history_15000_v2.csv")

area_encoder = LabelEncoder()
df["area_encoded"] = area_encoder.fit_transform(df["area"])

# ------------------------------------
# 2. Train-Test Split (DO THIS FIRST!)
# ------------------------------------
# Keep user_id in X for now so we can merge on it later
X = df[["user_id", "area_encoded", "slot_id", "day_of_week"]]
y = df["success"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# ------------------------------------
# 3. USER-LEVEL AGGREGATED FEATURES (Train Data Only)
# ------------------------------------
# Create a temporary training dataframe to calculate stats
train_df = X_train.copy()
train_df["success"] = y_train

# Calculate stats only on the training set
user_total = train_df.groupby("user_id")["success"].count().reset_index(name="user_total_deliveries")
user_success = train_df.groupby("user_id")["success"].mean().reset_index(name="user_success_rate")
user_slot = train_df.groupby(["user_id", "slot_id"])["success"].mean().reset_index(name="user_slot_success_rate")

# Global averages (used as a fallback for brand new users)
global_success_rate = train_df["success"].mean()

# ------------------------------------
# 4. Merge Features Back to Train and Test
# ------------------------------------
# Map stats to Training Data
X_train = X_train.merge(user_total, on="user_id", how="left")
X_train = X_train.merge(user_success, on="user_id", how="left")
X_train = X_train.merge(user_slot, on=["user_id", "slot_id"], how="left")

# Map stats to Testing Data
X_test = X_test.merge(user_total, on="user_id", how="left")
X_test = X_test.merge(user_success, on="user_id", how="left")
X_test = X_test.merge(user_slot, on=["user_id", "slot_id"], how="left")

# ------------------------------------
# 5. Handle "Cold Start" (Fill NaNs)
# ------------------------------------
# If a slot rate is missing, fallback to the user's overall rate
X_train["user_slot_success_rate"] = X_train["user_slot_success_rate"].fillna(X_train["user_success_rate"])
X_test["user_slot_success_rate"] = X_test["user_slot_success_rate"].fillna(X_test["user_success_rate"])

# If a user is completely new (in the test set), fallback to global averages
X_test["user_success_rate"] = X_test["user_success_rate"].fillna(global_success_rate)
X_test["user_slot_success_rate"] = X_test["user_slot_success_rate"].fillna(global_success_rate)
X_test["user_total_deliveries"] = X_test["user_total_deliveries"].fillna(0)

# Drop user_id before training, as the model only needs the numerical stats
X_train = X_train.drop(columns=["user_id"])
X_test = X_test.drop(columns=["user_id"])

# ------------------------------------
# 6. Train & Evaluate XGBoost
# ------------------------------------
# Keeping your exact tuned parameters!
model = xgb.XGBClassifier(
    objective="binary:logistic",
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    random_state=42
)

model.fit(X_train, y_train)

y_pred = model.predict(X_test)
y_prob = model.predict_proba(X_test)[:, 1]

print("Accuracy:", accuracy_score(y_test, y_pred))
print("AUC:", roc_auc_score(y_test, y_prob))

# ------------------------------------
# 7. Save Models
# ------------------------------------
joblib.dump(model, "slot_model_with_user.pkl")
joblib.dump(area_encoder, "area_encoder.pkl")

# Save the user stats dictionary so the backend can look them up later
user_stats_export = user_success.merge(user_total, on="user_id")
joblib.dump(user_stats_export.set_index("user_id").to_dict("index"), "user_history_stats.pkl")

print("✅ Leakage-free model and features saved successfully.")