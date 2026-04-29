from __future__ import annotations

import asyncio
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from core.config import settings
from schemas.routing_models import (
    AssignedParcel,
    BeatBinding,
    BeatRouteResponse,
    BeatVehicleInfo,
    DeliveryShipmentRouteItem,
    GeneratedBeatRoute,
    OptimizeBeatRouteRequest,
    PlanRoutesRequest,
    PlanRoutesResponse,
    RouteMetrics,
    RouteStop,
)


class RouteOptimizationConfigError(RuntimeError):
    pass


class GoogleRouteOptimizationService:
    CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"

    async def optimize_beat_route(self, request: OptimizeBeatRouteRequest) -> BeatRouteResponse:
        if not request.shipments:
            raise ValueError("At least one shipment is required to optimize a beat route")
        delivery_dates = {shipment.delivery_date for shipment in request.shipments}
        if len(delivery_dates) != 1:
            raise ValueError("All shipments in a beat route must share the same delivery_date")

        response_data = await self._call_google_api(request)
        return self._normalize_route_response(request, response_data)

    async def plan_routes(
        self,
        request: PlanRoutesRequest,
        assignments: list[AssignedParcel],
        beat_summaries,
    ) -> PlanRoutesResponse:
        shipments_by_id = {shipment.shipment_id: shipment for shipment in request.shipments}
        bindings = {binding.cluster_id: binding for binding in request.beat_bindings}

        beat_routes: list[GeneratedBeatRoute] = []
        for summary in beat_summaries:
            shipments = [
                shipments_by_id[shipment_id]
                for shipment_id in summary.shipment_ids
                if shipment_id in shipments_by_id
            ]
            if not shipments:
                continue

            binding = bindings.get(summary.cluster_id)
            beat_request = OptimizeBeatRouteRequest(
                office=request.office,
                beat=self._build_beat_vehicle(summary.cluster_id, binding, summary.beat_key),
                shipments=shipments,
                timezone=request.timezone,
                consider_traffic=request.consider_traffic,
                populate_polylines=request.populate_polylines,
            )
            route = await self.optimize_beat_route(beat_request)
            beat_routes.append(
                GeneratedBeatRoute(
                    cluster_id=summary.cluster_id,
                    beat_key=summary.beat_key,
                    route=route,
                )
            )

        return PlanRoutesResponse(
            office_id=request.office.office_id,
            assigned_parcels=assignments,
            beat_summaries=beat_summaries,
            beat_routes=beat_routes,
        )

    async def _call_google_api(self, request: OptimizeBeatRouteRequest) -> dict:
        project_id = settings.GOOGLE_ROUTE_OPT_PROJECT_ID
        credentials_path = settings.GOOGLE_APPLICATION_CREDENTIALS
        if not project_id:
            raise RouteOptimizationConfigError("GOOGLE_ROUTE_OPT_PROJECT_ID is not configured")
        if not credentials_path:
            raise RouteOptimizationConfigError("GOOGLE_APPLICATION_CREDENTIALS is not configured")

        try:
            import httpx
            from google.auth.transport.requests import Request as GoogleAuthRequest
            from google.oauth2 import service_account
        except ImportError as exc:
            raise RouteOptimizationConfigError(
                "Missing dependencies for Google Route Optimization. Install google-auth, requests, and httpx."
            ) from exc

        credentials = service_account.Credentials.from_service_account_file(
            credentials_path,
            scopes=[self.CLOUD_PLATFORM_SCOPE],
        )
        await asyncio.to_thread(credentials.refresh, GoogleAuthRequest())

        url = (
            "https://routeoptimization.googleapis.com/v1/projects/"
            f"{project_id}/locations/{settings.GOOGLE_ROUTE_OPT_LOCATION}:optimizeTours"
        )
        payload = self._build_google_payload(request)
        headers = {"Authorization": f"Bearer {credentials.token}"}

        async with httpx.AsyncClient(timeout=settings.ROUTE_OPT_TIMEOUT_SEC) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()

    def _build_google_payload(self, request: OptimizeBeatRouteRequest) -> dict:
        shift_start = self._combine_local_datetime(
            request.shipments[0].delivery_date,
            request.beat.shift_start,
            request.timezone,
        )
        shift_end = self._combine_local_datetime(
            request.shipments[0].delivery_date,
            request.beat.shift_end,
            request.timezone,
        )

        if shift_end <= shift_start:
            raise ValueError("Beat shift_end must be later than shift_start")

        shipments = [self._build_google_shipment(shipment, request) for shipment in request.shipments]
        vehicle_label = self._vehicle_label(request.beat, request.office.office_id)
        start_location = {"latitude": request.office.lat, "longitude": request.office.lng}

        return {
            "timeout": f"{settings.ROUTE_OPT_TIMEOUT_SEC}s",
            "considerRoadTraffic": request.consider_traffic,
            "populatePolylines": request.populate_polylines,
            "populateTransitionPolylines": request.populate_polylines,
            "model": {
                "globalStartTime": shift_start.isoformat(),
                "globalEndTime": shift_end.isoformat(),
                "shipments": shipments,
                "vehicles": [
                    {
                        "label": vehicle_label,
                        "startLocation": start_location,
                        "endLocation": start_location,
                        "startTimeWindows": [{"startTime": shift_start.isoformat(), "endTime": shift_end.isoformat()}],
                        "endTimeWindows": [{"startTime": shift_start.isoformat(), "endTime": shift_end.isoformat()}],
                    }
                ],
            },
        }

    def _build_google_shipment(
        self,
        shipment: DeliveryShipmentRouteItem,
        request: OptimizeBeatRouteRequest,
    ) -> dict:
        slot = shipment.preferred_slot or shipment.predicted_slot
        window_start, window_end = self._resolve_time_window(
            shipment.delivery_date,
            slot,
            request.beat.shift_start,
            request.beat.shift_end,
            request.timezone,
        )

        return {
            "label": shipment.shipment_id,
            "deliveries": [
                {
                    "arrivalLocation": {"latitude": shipment.lat, "longitude": shipment.lng},
                    "duration": f"{request.beat.service_time_sec}s",
                    "timeWindows": [{"startTime": window_start.isoformat(), "endTime": window_end.isoformat()}],
                }
            ],
        }

    def _normalize_route_response(
        self,
        request: OptimizeBeatRouteRequest,
        response_data: dict,
    ) -> BeatRouteResponse:
        shipments = {shipment.shipment_id: shipment for shipment in request.shipments}
        routes = response_data.get("routes", [])
        route_data = routes[0] if routes else {}
        visits = route_data.get("visits", [])
        transitions = route_data.get("transitions", [])
        skipped = response_data.get("skippedShipments", [])

        stops: list[RouteStop] = [
            RouteStop(
                seq=1,
                stop_type="start",
                lat=request.office.lat,
                lng=request.office.lng,
                eta=route_data.get("vehicleStartTime"),
            )
        ]

        for index, visit in enumerate(visits, start=2):
            shipment_id = visit.get("shipmentLabel")
            shipment = shipments.get(shipment_id)
            window_start = None
            window_end = None
            slot = None
            if shipment:
                slot = shipment.preferred_slot or shipment.predicted_slot
                start_dt, end_dt = self._resolve_time_window(
                    shipment.delivery_date,
                    slot,
                    request.beat.shift_start,
                    request.beat.shift_end,
                    request.timezone,
                )
                window_start = start_dt.isoformat()
                window_end = end_dt.isoformat()

            stops.append(
                RouteStop(
                    seq=index,
                    stop_type="delivery",
                    shipment_id=shipment_id,
                    tracking_number=shipment.tracking_number if shipment else None,
                    lat=shipment.lat if shipment else request.office.lat,
                    lng=shipment.lng if shipment else request.office.lng,
                    eta=visit.get("startTime"),
                    window_start=window_start,
                    window_end=window_end,
                    slot=slot,
                    google_shipment_label=shipment_id,
                )
            )

        stops.append(
            RouteStop(
                seq=len(stops) + 1,
                stop_type="end",
                lat=request.office.lat,
                lng=request.office.lng,
                eta=route_data.get("vehicleEndTime"),
            )
        )

        polyline = self._extract_polyline(route_data, transitions)
        metrics = RouteMetrics(
            distance_m=self._sum_meters(transitions, route_data),
            duration_s=self._sum_seconds(transitions, route_data),
            performed_shipments=len(visits),
            skipped_shipments=len(skipped),
        )

        return BeatRouteResponse(
            office_id=request.office.office_id,
            office_name=request.office.office_name,
            beat_id=request.beat.beat_id or request.beat.beat_code or "generated-beat",
            beat_code=request.beat.beat_code or request.beat.beat_id or "generated-beat",
            assigned_postman_id=request.beat.assigned_postman_id,
            vehicle_label=self._vehicle_label(request.beat, request.office.office_id),
            timezone=request.timezone,
            polyline=polyline,
            stops=stops,
            metrics=metrics,
            raw_response=response_data,
        )

    @staticmethod
    def _build_beat_vehicle(cluster_id: int, binding: BeatBinding | None, beat_key: str) -> BeatVehicleInfo:
        beat_id = binding.beat_id if binding and binding.beat_id else beat_key
        beat_code = binding.beat_code if binding and binding.beat_code else f"BEAT-{cluster_id}"
        return BeatVehicleInfo(
            beat_id=beat_id,
            beat_code=beat_code,
            assigned_postman_id=binding.assigned_postman_id if binding else None,
            vehicle_label=binding.vehicle_label if binding else None,
            shift_start=settings.DEFAULT_SHIFT_START,
            shift_end=settings.DEFAULT_SHIFT_END,
            service_time_sec=settings.DEFAULT_SERVICE_TIME_SEC,
        )

    @staticmethod
    def _vehicle_label(beat: BeatVehicleInfo, office_id: str) -> str:
        if beat.vehicle_label:
            return beat.vehicle_label
        if beat.assigned_postman_id:
            return beat.assigned_postman_id
        if beat.beat_code:
            return f"{office_id}:{beat.beat_code}"
        if beat.beat_id:
            return beat.beat_id
        return f"{office_id}:UNASSIGNED"

    @staticmethod
    def _extract_polyline(route_data: dict, transitions: list[dict]) -> str | None:
        route_polyline = route_data.get("routePolyline") or {}
        encoded = route_polyline.get("points")
        if encoded:
            return encoded

        for transition in transitions:
            polyline = transition.get("routePolyline") or {}
            encoded = polyline.get("points")
            if encoded:
                return encoded

        return None

    @staticmethod
    def _sum_meters(transitions: list[dict], route_data: dict) -> int | None:
        values = [transition.get("travelDistanceMeters") for transition in transitions if transition.get("travelDistanceMeters") is not None]
        if values:
            return int(sum(values))
        metrics = route_data.get("metrics") or {}
        distance = metrics.get("travelDistanceMeters")
        return int(distance) if distance is not None else None

    @staticmethod
    def _sum_seconds(transitions: list[dict], route_data: dict) -> int | None:
        seconds = []
        for transition in transitions:
            duration = transition.get("totalDuration") or transition.get("travelDuration")
            parsed = GoogleRouteOptimizationService._parse_duration_seconds(duration)
            if parsed is not None:
                seconds.append(parsed)
        if seconds:
            return int(sum(seconds))
        metrics = route_data.get("metrics") or {}
        duration = metrics.get("totalDuration") or metrics.get("travelDuration")
        return GoogleRouteOptimizationService._parse_duration_seconds(duration)

    @staticmethod
    def _parse_duration_seconds(value: str | None) -> int | None:
        if not value or not value.endswith("s"):
            return None
        try:
            return int(float(value[:-1]))
        except ValueError:
            return None

    @staticmethod
    def _resolve_time_window(
        delivery_date: date,
        slot: str | None,
        shift_start: str,
        shift_end: str,
        timezone_name: str,
    ) -> tuple[datetime, datetime]:
        if slot == "10_12":
            return (
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "10:00", timezone_name),
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "12:00", timezone_name),
            )
        if slot == "12_02":
            return (
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "12:00", timezone_name),
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "14:00", timezone_name),
            )
        if slot == "02_04":
            return (
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "14:00", timezone_name),
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "16:00", timezone_name),
            )
        if slot == "04_06":
            return (
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "16:00", timezone_name),
                GoogleRouteOptimizationService._combine_local_datetime(delivery_date, "18:00", timezone_name),
            )

        return (
            GoogleRouteOptimizationService._combine_local_datetime(delivery_date, shift_start, timezone_name),
            GoogleRouteOptimizationService._combine_local_datetime(delivery_date, shift_end, timezone_name),
        )

    @staticmethod
    def _combine_local_datetime(base_date: date, hhmm: str, timezone_name: str) -> datetime:
        hour_text, minute_text = hhmm.split(":")
        local_time = time(hour=int(hour_text), minute=int(minute_text))
        return datetime.combine(base_date, local_time, tzinfo=ZoneInfo(timezone_name))
