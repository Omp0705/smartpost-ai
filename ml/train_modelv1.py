import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, roc_auc_score
import joblib

# -----------------------------
# 1. Load Dataset
# -----------------------------
df = pd.read_csv("delivery_history_15000.csv")

# -----------------------------
# 2. Encode Categorical Feature
# -----------------------------
area_encoder = LabelEncoder()
df["area_encoded"] = area_encoder.fit_transform(df["area"])

# -----------------------------
# 3. Define Features and Target
# -----------------------------
X = df[["area_encoded", "slot_id", "day_of_week"]]
y = df["success"]

# -----------------------------
# 4. Train-Test Split
# -----------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# -----------------------------
# 5. Initialize XGBoost Model
# -----------------------------
model = xgb.XGBClassifier(
    objective="binary:logistic",
    n_estimators=200,
    max_depth=5,
    learning_rate=0.1,
    random_state=42
)

# -----------------------------
# 6. Train Model
# -----------------------------
model.fit(X_train, y_train)

# -----------------------------
# 7. Evaluate Model
# -----------------------------
y_pred = model.predict(X_test)
y_prob = model.predict_proba(X_test)[:, 1]

accuracy = accuracy_score(y_test, y_pred)
auc = roc_auc_score(y_test, y_prob)

print("Accuracy:", accuracy)
print("AUC:", auc)

# -----------------------------
# 8. Save Model & Encoder
# -----------------------------
joblib.dump(model, "slot_model.pkl")
joblib.dump(area_encoder, "area_encoder.pkl")

print("Model and encoder saved successfully.")