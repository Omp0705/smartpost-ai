from fastapi import APIRouter, HTTPException

from api.services.route_optimization_service import (
    GoogleRouteOptimizationService,
    RouteOptimizationConfigError,
)
from api.services.routing_service import RoutingService
from schemas.routing_models import (
    BeatRouteResponse,
    OptimizeBeatRouteRequest,
    ParcelDTO,
    PlanRoutesRequest,
    PlanRoutesResponse,
    RoutingRequest,
    RoutingResponse,
)


router = APIRouter()
routing_service = RoutingService()
route_optimization_service = GoogleRouteOptimizationService()


@router.post("/generate-delivery-beats", response_model=RoutingResponse)
async def generate_delivery_beats(request: RoutingRequest) -> RoutingResponse:
    try:
        assignments = routing_service.generate_clusters(
            request.parcels,
            request.config,
            office_id=request.office_id,
        )
        beat_summaries = routing_service.summarize_assignments(assignments)
        return RoutingResponse(
            office_id=request.office_id,
            assigned_parcels=assignments,
            beat_summaries=beat_summaries,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Clustering failed: {str(exc)}") from exc


@router.post("/optimize-beat-route", response_model=BeatRouteResponse)
async def optimize_beat_route(request: OptimizeBeatRouteRequest) -> BeatRouteResponse:
    try:
        return await route_optimization_service.optimize_beat_route(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RouteOptimizationConfigError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Route optimization failed: {str(exc)}") from exc


@router.post("/plan-routes", response_model=PlanRoutesResponse)
async def plan_routes(request: PlanRoutesRequest) -> PlanRoutesResponse:
    try:
        cluster_input = [
            ParcelDTO(
                id=shipment.shipment_id,
                lat=shipment.lat,
                lng=shipment.lng,
                tracking_number=shipment.tracking_number,
                preferred_slot=shipment.preferred_slot,
                predicted_slot=shipment.predicted_slot,
                delivery_date=shipment.delivery_date,
                address_label=shipment.address_label,
            )
            for shipment in request.shipments
        ]
        assignments = routing_service.generate_clusters(
            cluster_input,
            request.routing_config,
            office_id=request.office.office_id,
        )
        beat_summaries = routing_service.summarize_assignments(assignments)
        return await route_optimization_service.plan_routes(request, assignments, beat_summaries)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RouteOptimizationConfigError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Route planning failed: {str(exc)}") from exc
