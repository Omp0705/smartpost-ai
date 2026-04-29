from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from api.routes import router as api_router
from api.routing import router as routing_router
from core.config import settings
from ml.time_slot_prediction.v7 import get_time_slot_prediction_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_time_slot_prediction_service()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
)

app.include_router(api_router, prefix="/api")
app.include_router(routing_router, prefix="/api/routing", tags=["Spatial Routing"])

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5500, reload=True)
