import pandas as pd
import numpy as np
import joblib

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, roc_auc_score

from xgboost import XGBClassifier


# ===============================
# LOAD DATASET
# ===============================

df = pd.read_csv("delivery_history_v6.csv")

# Target
y = df["success"]

# Features used for training
feature_cols = [
    "area",
    "pin_code_cluster",
    "address_type",
    "initial_sender_slot",
    "final_attempt_slot",
    "day_of_week",
    "is_weekend",
    "attempt_number",
    "previous_failed_attempts",
    "availability_flexibility",
    "reschedule_tendency",
    "customer_history_count"
]

X = df[feature_cols]


# ===============================
# CATEGORICAL + NUMERIC COLUMNS
# ===============================

categorical_cols = [
    "area",
    "pin_code_cluster",
    "address_type",
    "initial_sender_slot",
    "final_attempt_slot",
    "availability_flexibility"
]

numeric_cols = [
    "day_of_week",
    "is_weekend",
    "attempt_number",
    "previous_failed_attempts",
    "reschedule_tendency",
    "customer_history_count"
]


# ===============================
# PREPROCESSING PIPELINE
# ===============================

preprocessor = ColumnTransformer(
    transformers=[
        (
            "cat",
            OneHotEncoder(handle_unknown="ignore"),
            categorical_cols
        ),
        (
            "num",
            "passthrough",
            numeric_cols
        )
    ]
)


# ===============================
# MODEL (XGBOOST)
# ===============================

model = XGBClassifier(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.9,
    colsample_bytree=0.9,
    eval_metric="logloss",
    random_state=42
)


# ===============================
# FULL PIPELINE
# ===============================

pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("model", model)
])


# ===============================
# TRAIN / TEST SPLIT
# ===============================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)


# ===============================
# TRAIN MODEL
# ===============================

pipeline.fit(X_train, y_train)


# ===============================
# EVALUATE MODEL
# ===============================

y_pred = pipeline.predict(X_test)
y_prob = pipeline.predict_proba(X_test)[:, 1]

accuracy = accuracy_score(y_test, y_pred)
auc = roc_auc_score(y_test, y_prob)

print("Accuracy:", round(accuracy, 4))
print("AUC:", round(auc, 4))


# ===============================
# SAVE MODEL
# ===============================

joblib.dump(pipeline, "delivery_slot_model.pkl")

print("Model saved!")