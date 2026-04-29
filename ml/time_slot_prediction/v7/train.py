from __future__ import annotations

import joblib
import pandas as pd
import xgboost as xgb
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.preprocessing import LabelEncoder

from .artifacts import DATASET_FILE, ENCODER_FILE, FEATURE_REFERENCE_FILE, MODEL_FILE
from .constants import FEATURE_COLUMNS, SAFE_CATEGORICAL_COLUMNS


def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATASET_FILE)
    df["booking_date"] = pd.to_datetime(df["booking_date"])
    df["delivery_date"] = pd.to_datetime(df["delivery_date"])
    df = df.sort_values(["delivery_date", "consignment_id", "attempt_number"]).reset_index(drop=True)

    df["candidate_slot"] = df["final_attempt_slot"]
    df["days_from_booking_to_delivery"] = (
        df["delivery_date"] - df["booking_date"]
    ).dt.days
    df["slot_is_initial_sender_choice"] = (
        df["candidate_slot"] == df["initial_sender_slot"]
    ).astype(int)

    return df


def _rolling_rate(df: pd.DataFrame, group_cols: list[str], value_col: str, prefix: str) -> pd.DataFrame:
    grouped = df.groupby(group_cols, sort=False)[value_col]
    prev_count = grouped.cumcount()
    prev_sum = grouped.cumsum() - df[value_col]

    df[f"{prefix}_deliveries"] = prev_count
    df[f"{prefix}_success_rate"] = prev_sum.div(prev_count.where(prev_count > 0)).fillna(pd.NA)
    return df


def add_past_only_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    customer_group = df.groupby("customer_id", sort=False)
    customer_prev_deliveries = customer_group.cumcount()
    customer_prev_success_sum = customer_group["success"].cumsum() - df["success"]
    customer_prev_change_sum = customer_group["recipient_changed_slot_flag"].cumsum() - df["recipient_changed_slot_flag"]

    df["customer_prev_deliveries"] = customer_prev_deliveries
    df["customer_prev_success_rate"] = customer_prev_success_sum.div(
        customer_prev_deliveries.where(customer_prev_deliveries > 0)
    ).fillna(pd.NA)
    df["customer_prev_change_rate"] = customer_prev_change_sum.div(
        customer_prev_deliveries.where(customer_prev_deliveries > 0)
    ).fillna(pd.NA)

    df = _rolling_rate(df, ["customer_id", "candidate_slot"], "success", "customer_prev_slot")
    df = _rolling_rate(df, ["area", "candidate_slot"], "success", "area_prev_slot")
    df = _rolling_rate(df, ["address_type", "candidate_slot"], "success", "address_prev_slot")
    df = _rolling_rate(df, ["pin_code_cluster", "candidate_slot"], "success", "pin_prev_slot")
    df = _rolling_rate(df, ["candidate_slot"], "success", "global_prev_slot")

    global_prev_success_sum = df["success"].cumsum() - df["success"]
    global_prev_count = pd.Series(range(len(df)), index=df.index)
    df["global_prev_success_rate"] = global_prev_success_sum.div(
        global_prev_count.where(global_prev_count > 0)
    ).fillna(df["success"].mean())

    df["customer_prev_success_rate"] = df["customer_prev_success_rate"].fillna(df["global_prev_success_rate"])
    df["customer_prev_slot_success_rate"] = df["customer_prev_slot_success_rate"].fillna(df["customer_prev_success_rate"])
    df["customer_prev_change_rate"] = df["customer_prev_change_rate"].fillna(0.0)
    df["area_prev_slot_success_rate"] = df["area_prev_slot_success_rate"].fillna(df["global_prev_slot_success_rate"])
    df["address_prev_slot_success_rate"] = df["address_prev_slot_success_rate"].fillna(df["global_prev_slot_success_rate"])
    df["pin_prev_slot_success_rate"] = df["pin_prev_slot_success_rate"].fillna(df["area_prev_slot_success_rate"])
    df["global_prev_slot_success_rate"] = df["global_prev_slot_success_rate"].fillna(df["global_prev_success_rate"])

    for count_column in [
        "customer_prev_slot_deliveries",
        "area_prev_slot_deliveries",
        "address_prev_slot_deliveries",
        "pin_prev_slot_deliveries",
        "global_prev_slot_deliveries",
    ]:
        df[count_column] = df[count_column].fillna(0)

    df["customer_slot_lift"] = (
        df["customer_prev_slot_success_rate"] - df["customer_prev_success_rate"]
    )
    df["area_slot_lift"] = (
        df["area_prev_slot_success_rate"] - df["global_prev_slot_success_rate"]
    )
    df["address_slot_lift"] = (
        df["address_prev_slot_success_rate"] - df["global_prev_slot_success_rate"]
    )
    df["pin_slot_lift"] = (
        df["pin_prev_slot_success_rate"] - df["area_prev_slot_success_rate"]
    )
    df["cold_start_customer_flag"] = (df["customer_prev_deliveries"] < 3).astype(int)

    return df


def split_timewise(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train_end = df["delivery_date"].quantile(0.70)
    valid_end = df["delivery_date"].quantile(0.85)

    train_df = df[df["delivery_date"] < train_end].copy()
    valid_df = df[(df["delivery_date"] >= train_end) & (df["delivery_date"] < valid_end)].copy()
    test_df = df[df["delivery_date"] >= valid_end].copy()
    return train_df, valid_df, test_df


def fit_encoders(train_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, LabelEncoder]]:
    train_df = train_df.copy()
    encoders: dict[str, LabelEncoder] = {}

    for column in SAFE_CATEGORICAL_COLUMNS:
        encoder = LabelEncoder()
        train_df[f"{column}_encoded"] = encoder.fit_transform(train_df[column].astype(str))
        encoders[column] = encoder

    return train_df, encoders


def apply_encoders(df: pd.DataFrame, encoders: dict[str, LabelEncoder]) -> pd.DataFrame:
    df = df.copy()

    for column, encoder in encoders.items():
        fallback = encoder.classes_[0]
        values = df[column].astype(str)
        values = values.where(values.isin(encoder.classes_), fallback)
        df[f"{column}_encoded"] = encoder.transform(values)

    return df


def summarize_split(name: str, df: pd.DataFrame) -> None:
    print(
        f"{name}: rows={len(df)} success_rate={df['success'].mean():.4f} "
        f"date_range={df['delivery_date'].min().date()} to {df['delivery_date'].max().date()}"
    )


def main() -> None:
    df = load_data()
    df = add_past_only_features(df)

    train_df, valid_df, test_df = split_timewise(df)
    summarize_split("Train", train_df)
    summarize_split("Valid", valid_df)
    summarize_split("Test", test_df)

    train_df, encoders = fit_encoders(train_df)
    valid_df = apply_encoders(valid_df, encoders)
    test_df = apply_encoders(test_df, encoders)

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["success"]
    X_valid = valid_df[FEATURE_COLUMNS]
    y_valid = valid_df["success"]
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df["success"]

    model = xgb.XGBClassifier(
        objective="binary:logistic",
        eval_metric="auc",
        n_estimators=1200,
        learning_rate=0.03,
        max_depth=4,
        min_child_weight=8,
        gamma=0.3,
        subsample=0.75,
        colsample_bytree=0.75,
        reg_alpha=0.8,
        reg_lambda=3.0,
        early_stopping_rounds=60,
        random_state=42,
    )

    model.fit(
        X_train,
        y_train,
        eval_set=[(X_valid, y_valid)],
        verbose=False,
    )

    best_iteration = getattr(model, "best_iteration", None)
    predict_kwargs = {}
    if best_iteration is not None:
        predict_kwargs["iteration_range"] = (0, best_iteration + 1)

    valid_prob = model.predict_proba(X_valid, **predict_kwargs)[:, 1]
    test_prob = model.predict_proba(X_test, **predict_kwargs)[:, 1]
    train_prob = model.predict_proba(X_train, **predict_kwargs)[:, 1]
    test_pred = (test_prob >= 0.5).astype(int)

    print("\nFinal Model Evaluation (V7)")
    print("Validation AUC:", round(roc_auc_score(y_valid, valid_prob), 4))
    print("Test Accuracy:", round(accuracy_score(y_test, test_pred), 4))
    print("Test AUC:", round(roc_auc_score(y_test, test_prob), 4))
    print("Train AUC:", round(roc_auc_score(y_train, train_prob), 4))
    if best_iteration is not None:
        print("Best Iteration:", best_iteration + 1)

    importance = (
        pd.Series(model.feature_importances_, index=FEATURE_COLUMNS)
        .sort_values(ascending=False)
        .head(15)
    )
    print("\nTop Feature Importances")
    print(importance.round(4))

    reference = {
        "feature_columns": FEATURE_COLUMNS,
        "safe_categorical_columns": SAFE_CATEGORICAL_COLUMNS,
    }

    joblib.dump(model, MODEL_FILE)
    joblib.dump(reference, FEATURE_REFERENCE_FILE)
    joblib.dump(encoders, ENCODER_FILE)

    print(f"\nSaved model to {MODEL_FILE}")
    print(f"Saved feature references to {FEATURE_REFERENCE_FILE}")
    print(f"Saved encoders to {ENCODER_FILE}")


if __name__ == "__main__":
    main()
