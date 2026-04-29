from pathlib import Path

import joblib
import pandas as pd
import xgboost as xgb
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.preprocessing import LabelEncoder


DATA_FILE = Path("delivery_history_v6.csv")
MODEL_FILE = "smartpost_model_v6.pkl"
FEATURE_REF_FILE = "smartpost_feature_reference_v6.pkl"
ENCODER_FILE = "smartpost_encoders_v6.pkl"


def add_base_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    df["booking_date"] = pd.to_datetime(df["booking_date"])
    df["delivery_date"] = pd.to_datetime(df["delivery_date"])

    df["candidate_slot"] = df["final_attempt_slot"]
    df["days_from_booking_to_delivery"] = (
        df["delivery_date"] - df["booking_date"]
    ).dt.days
    df["slot_is_initial_sender_choice"] = (
        df["candidate_slot"] == df["initial_sender_slot"]
    ).astype(int)
    df["slot_is_recipient_selected"] = (
        df["recipient_selected_slot"] == df["candidate_slot"]
    ).astype(int)
    df["sender_recipient_slot_diff"] = (
        df["initial_sender_slot"] != df["recipient_selected_slot"]
    ).astype(int)
    df["is_retry_attempt"] = (df["attempt_number"] > 1).astype(int)

    return df


def fit_encoders(df: pd.DataFrame):
    encoders = {}
    for column in [
        "area",
        "pin_code_cluster",
        "address_type",
        "initial_sender_slot",
        "recipient_selected_slot",
        "candidate_slot",
        "slot_change_source",
        "availability_flexibility",
        "failure_type",
    ]:
        encoder = LabelEncoder()
        df[f"{column}_encoded"] = encoder.fit_transform(df[column].astype(str))
        encoders[column] = encoder
    return df, encoders


def apply_encoders(df: pd.DataFrame, encoders):
    df = df.copy()
    for column, encoder in encoders.items():
        known = set(encoder.classes_)
        values = df[column].astype(str).where(df[column].astype(str).isin(known), encoder.classes_[0])
        df[f"{column}_encoded"] = encoder.transform(values)
    return df


def build_reference_tables(train_df: pd.DataFrame):
    global_rate = train_df["success"].mean()

    reference = {
        "global_rate": global_rate,
        "customer_success": train_df.groupby("customer_id")["success"]
        .agg(["mean", "count"])
        .reset_index()
        .rename(columns={"mean": "customer_success_rate", "count": "customer_delivery_count"}),
        "customer_slot_success": train_df.groupby(["customer_id", "candidate_slot"])["success"]
        .mean()
        .reset_index(name="customer_slot_success_rate"),
        "area_slot_success": train_df.groupby(["area", "candidate_slot"])["success"]
        .mean()
        .reset_index(name="area_slot_success_rate"),
        "address_slot_success": train_df.groupby(["address_type", "candidate_slot"])["success"]
        .mean()
        .reset_index(name="address_slot_success_rate"),
        "pin_slot_success": train_df.groupby(["pin_code_cluster", "candidate_slot"])["success"]
        .mean()
        .reset_index(name="pin_slot_success_rate"),
        "slot_success": train_df.groupby("candidate_slot")["success"]
        .mean()
        .reset_index(name="slot_success_rate"),
        "customer_change_rate": train_df.groupby("customer_id")["recipient_changed_slot_flag"]
        .mean()
        .reset_index(name="customer_slot_change_rate"),
    }
    return reference


def engineer_features(df: pd.DataFrame, reference) -> pd.DataFrame:
    df = df.copy()

    df = df.merge(reference["customer_success"], on="customer_id", how="left")
    df = df.merge(reference["customer_slot_success"], on=["customer_id", "candidate_slot"], how="left")
    df = df.merge(reference["area_slot_success"], on=["area", "candidate_slot"], how="left")
    df = df.merge(reference["address_slot_success"], on=["address_type", "candidate_slot"], how="left")
    df = df.merge(reference["pin_slot_success"], on=["pin_code_cluster", "candidate_slot"], how="left")
    df = df.merge(reference["slot_success"], on="candidate_slot", how="left")
    df = df.merge(reference["customer_change_rate"], on="customer_id", how="left")

    df["customer_success_rate"] = df["customer_success_rate"].fillna(reference["global_rate"])
    df["customer_delivery_count"] = df["customer_delivery_count"].fillna(0)
    df["customer_slot_success_rate"] = df["customer_slot_success_rate"].fillna(df["customer_success_rate"])
    df["area_slot_success_rate"] = df["area_slot_success_rate"].fillna(df["slot_success_rate"])
    df["address_slot_success_rate"] = df["address_slot_success_rate"].fillna(df["slot_success_rate"])
    df["pin_slot_success_rate"] = df["pin_slot_success_rate"].fillna(df["area_slot_success_rate"])
    df["slot_success_rate"] = df["slot_success_rate"].fillna(reference["global_rate"])
    df["customer_slot_change_rate"] = df["customer_slot_change_rate"].fillna(0.0)

    df["customer_slot_lift"] = (
        df["customer_slot_success_rate"] - df["customer_success_rate"]
    )
    df["area_vs_slot_lift"] = (
        df["area_slot_success_rate"] - df["slot_success_rate"]
    )
    df["address_vs_slot_lift"] = (
        df["address_slot_success_rate"] - df["slot_success_rate"]
    )
    df["pin_vs_area_lift"] = (
        df["pin_slot_success_rate"] - df["area_slot_success_rate"]
    )
    df["cold_start_customer_flag"] = (df["customer_delivery_count"] < 3).astype(int)

    return df


FEATURE_COLUMNS = [
    "area_encoded",
    "pin_code_cluster_encoded",
    "address_type_encoded",
    "initial_sender_slot_encoded",
    "recipient_selected_slot_encoded",
    "candidate_slot_encoded",
    "slot_change_source_encoded",
    "availability_flexibility_encoded",
    "recipient_changed_slot_flag",
    "day_of_week",
    "week_of_month",
    "is_weekend",
    "attempt_number",
    "previous_failed_attempts",
    "customer_history_count",
    "days_from_booking_to_delivery",
    "slot_is_initial_sender_choice",
    "slot_is_recipient_selected",
    "sender_recipient_slot_diff",
    "is_retry_attempt",
    "customer_success_rate",
    "customer_delivery_count",
    "customer_slot_success_rate",
    "area_slot_success_rate",
    "address_slot_success_rate",
    "pin_slot_success_rate",
    "slot_success_rate",
    "customer_slot_change_rate",
    "customer_slot_lift",
    "area_vs_slot_lift",
    "address_vs_slot_lift",
    "pin_vs_area_lift",
    "cold_start_customer_flag",
]


def main():
    df = pd.read_csv(DATA_FILE)
    df = add_base_features(df)
    df = df.sort_values(["delivery_date", "consignment_id", "attempt_number"]).reset_index(drop=True)

    cutoff = df["delivery_date"].quantile(0.80)
    train_df = df[df["delivery_date"] < cutoff].copy()
    test_df = df[df["delivery_date"] >= cutoff].copy()

    train_df, encoders = fit_encoders(train_df)
    test_df = apply_encoders(test_df, encoders)

    reference = build_reference_tables(train_df)
    train_df = engineer_features(train_df, reference)
    test_df = engineer_features(test_df, reference)

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["success"]
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df["success"]

    model = xgb.XGBClassifier(
        objective="binary:logistic",
        eval_metric="auc",
        n_estimators=500,
        learning_rate=0.05,
        max_depth=5,
        min_child_weight=3,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_alpha=0.1,
        reg_lambda=1.5,
        random_state=42,
    )

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)[:, 1]
    train_prob = model.predict_proba(X_train)[:, 1]

    print("\nFinal Model Evaluation (V6)")
    print("Test Accuracy:", round(accuracy_score(y_test, y_pred), 4))
    print("Test AUC:", round(roc_auc_score(y_test, y_prob), 4))
    print("Train AUC:", round(roc_auc_score(y_train, train_prob), 4))

    importance = (
        pd.Series(model.feature_importances_, index=FEATURE_COLUMNS)
        .sort_values(ascending=False)
        .head(12)
    )
    print("\nTop Feature Importances")
    print(importance.round(4))

    joblib.dump(model, MODEL_FILE)
    joblib.dump(reference, FEATURE_REF_FILE)
    joblib.dump(encoders, ENCODER_FILE)

    print(f"\nSaved model to {MODEL_FILE}")
    print(f"Saved feature references to {FEATURE_REF_FILE}")
    print(f"Saved encoders to {ENCODER_FILE}")


if __name__ == "__main__":
    main()
