from pathlib import Path


PACKAGE_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = PACKAGE_DIR / "artifacts"

DATASET_FILE = ARTIFACTS_DIR / "delivery_history_v6.csv"
MODEL_FILE = ARTIFACTS_DIR / "smartpost_model_v7.pkl"
FEATURE_REFERENCE_FILE = ARTIFACTS_DIR / "smartpost_feature_reference_v7.pkl"
ENCODER_FILE = ARTIFACTS_DIR / "smartpost_encoders_v7.pkl"
