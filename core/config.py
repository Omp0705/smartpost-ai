from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "SmartPost Time Slot Inference API"
    VERSION: str = "1.0.0"
    TIME_SLOT_MODEL_VERSION: str = "v7"
    TIME_SLOT_ARTIFACTS_DIR: str = "ml/time_slot_prediction/v7/artifacts"
    GOOGLE_ROUTE_OPT_PROJECT_ID: str = ""
    GOOGLE_ROUTE_OPT_LOCATION: str = "global"
    GOOGLE_APPLICATION_CREDENTIALS: str = ""
    ROUTE_OPT_TIMEOUT_SEC: int = 30
    DEFAULT_SHIFT_START: str = "09:00"
    DEFAULT_SHIFT_END: str = "18:00"
    DEFAULT_SERVICE_TIME_SEC: int = 180
    ROUTING_TIMEZONE: str = "Asia/Kolkata"


settings = Settings()
