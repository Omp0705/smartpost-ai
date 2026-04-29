# SmartPost AI Routing API

This FastAPI service provides:

1. Time-slot prediction for shipments
2. Delivery beat generation using clustering
3. Beat-wise route optimization using Google Route Optimization API


## Base URL

When running locally through `uvicorn`, the API is exposed from:

```text
http://localhost:5500
```

All routing endpoints are mounted under:

```text
/api/routing
```


## Environment Setup

Create a `.env` file in the project root using [.env.example](D:/smartpost-web/smartpost-ai/.env.example).

Required keys:

```env
GOOGLE_ROUTE_OPT_PROJECT_ID=your-gcp-project-id
GOOGLE_ROUTE_OPT_LOCATION=global
GOOGLE_APPLICATION_CREDENTIALS=./secrets/route-opt-sa.json
ROUTE_OPT_TIMEOUT_SEC=30
DEFAULT_SHIFT_START=09:00
DEFAULT_SHIFT_END=18:00
DEFAULT_SERVICE_TIME_SEC=180
ROUTING_TIMEZONE=Asia/Kolkata
```

Notes:

1. `GOOGLE_APPLICATION_CREDENTIALS` must point to the service-account JSON file.
2. Google Route Optimization uses OAuth/service-account auth, not only API key auth.
3. Spring Boot should remain the persistence owner and store the route responses in PostgreSQL.


## Install Dependencies

```bash
pip install -r requirements.txt
```


## Run the API

```bash
uvicorn main:app --host 0.0.0.0 --port 5500 --reload
```


## Available Endpoints

### `GET /api/health`

Basic health check.

Response:

```json
{
  "status": "ok"
}
```


### `POST /api/time-slot/predict`

Ranks candidate delivery slots using the V7 time-slot model.

Example request:

```json
{
  "customer_id": "CUST0416",
  "area": "Nehru Place",
  "pin_code_cluster": "110019",
  "address_type": "OFFICE",
  "initial_sender_slot": "10_12",
  "booking_date": "2026-03-10",
  "delivery_date": "2026-03-12",
  "previous_failed_attempts": 0,
  "attempt_number": 1,
  "candidate_slots": ["10_12", "12_02", "02_04", "04_06"]
}
```


### `POST /api/routing/generate-delivery-beats`

Clusters shipments into beat groups for one post office.

Use this when Spring only wants beat assignment and will optimize later.

Example request:

```json
{
  "office_id": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111",
  "parcels": [
    {
      "id": "6b5f54bb-efc3-4f0b-8d60-5671b94f1101",
      "lat": 19.1662,
      "lng": 72.9951,
      "tracking_number": "SP-ABCD1234",
      "preferred_slot": "SLOT_10_12",
      "predicted_slot": "10_12",
      "delivery_date": "2026-04-29",
      "address_label": "Sector 3, Airoli"
    },
    {
      "id": "7c8d6d9b-209f-4ce4-8f86-9c81fd0d2002",
      "lat": 19.1671,
      "lng": 72.9963,
      "tracking_number": "SP-EFGH5678",
      "preferred_slot": "12_02",
      "predicted_slot": "12_02",
      "delivery_date": "2026-04-29",
      "address_label": "Sector 4, Airoli"
    }
  ],
  "config": {
    "radius_km": 3.0,
    "min_parcels_per_beat": 3,
    "orphan_assignment_radius_km": 5.0
  }
}
```

Example response:

```json
{
  "office_id": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111",
  "assigned_parcels": [
    {
      "id": "6b5f54bb-efc3-4f0b-8d60-5671b94f1101",
      "lat": 19.1662,
      "lng": 72.9951,
      "cluster_id": 0,
      "beat_key": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111:BEAT:0"
    }
  ],
  "beat_summaries": [
    {
      "cluster_id": 0,
      "beat_key": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111:BEAT:0",
      "shipment_count": 2,
      "shipment_ids": [
        "6b5f54bb-efc3-4f0b-8d60-5671b94f1101",
        "7c8d6d9b-209f-4ce4-8f86-9c81fd0d2002"
      ],
      "centroid_lat": 19.16665,
      "centroid_lng": 72.9957
    }
  ]
}
```


### `POST /api/routing/optimize-beat-route`

Optimizes one beat for one post office.

Use this when Spring already knows the beat and assigned postman.

Example request:

```json
{
  "office": {
    "office_id": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111",
    "office_name": "Airoli Post Office",
    "lat": 19.1515,
    "lng": 72.9926
  },
  "beat": {
    "beat_id": "cb4ec7cc-762e-4460-88d7-d2db1f7cc001",
    "beat_code": "AIROLI-BEAT-01",
    "assigned_postman_id": "c9d45331-5519-4d1f-9710-0b647b2af001",
    "vehicle_label": "MH-01-POST-12",
    "shift_start": "09:00",
    "shift_end": "18:00",
    "service_time_sec": 180
  },
  "shipments": [
    {
      "shipment_id": "6b5f54bb-efc3-4f0b-8d60-5671b94f1101",
      "tracking_number": "SP-ABCD1234",
      "lat": 19.1662,
      "lng": 72.9951,
      "delivery_date": "2026-04-29",
      "preferred_slot": "SLOT_10_12",
      "predicted_slot": "10_12",
      "address_label": "Sector 3, Airoli"
    }
  ],
  "timezone": "Asia/Kolkata",
  "consider_traffic": true,
  "populate_polylines": true
}
```

Example response shape:

```json
{
  "office_id": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111",
  "office_name": "Airoli Post Office",
  "beat_id": "cb4ec7cc-762e-4460-88d7-d2db1f7cc001",
  "beat_code": "AIROLI-BEAT-01",
  "assigned_postman_id": "c9d45331-5519-4d1f-9710-0b647b2af001",
  "vehicle_label": "MH-01-POST-12",
  "timezone": "Asia/Kolkata",
  "polyline": "encoded-polyline",
  "stops": [
    {
      "seq": 1,
      "stop_type": "start",
      "lat": 19.1515,
      "lng": 72.9926,
      "eta": "2026-04-29T09:00:00+05:30"
    },
    {
      "seq": 2,
      "stop_type": "delivery",
      "shipment_id": "6b5f54bb-efc3-4f0b-8d60-5671b94f1101",
      "tracking_number": "SP-ABCD1234",
      "lat": 19.1662,
      "lng": 72.9951,
      "eta": "2026-04-29T10:11:00+05:30",
      "window_start": "2026-04-29T10:00:00+05:30",
      "window_end": "2026-04-29T12:00:00+05:30",
      "slot": "10_12",
      "google_shipment_label": "6b5f54bb-efc3-4f0b-8d60-5671b94f1101"
    },
    {
      "seq": 3,
      "stop_type": "end",
      "lat": 19.1515,
      "lng": 72.9926,
      "eta": "2026-04-29T13:25:00+05:30"
    }
  ],
  "metrics": {
    "distance_m": 13240,
    "duration_s": 10400,
    "performed_shipments": 1,
    "skipped_shipments": 0
  },
  "raw_response": {}
}
```


### `POST /api/routing/plan-routes`

Full routing workflow for one office:

1. Cluster shipments into beats
2. Optimize each beat one by one
3. Return beat assignments and optimized routes together

Use this when Spring wants one call for the complete office routing plan.

Example request:

```json
{
  "office": {
    "office_id": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111",
    "office_name": "Airoli Post Office",
    "lat": 19.1515,
    "lng": 72.9926
  },
  "shipments": [
    {
      "shipment_id": "6b5f54bb-efc3-4f0b-8d60-5671b94f1101",
      "tracking_number": "SP-ABCD1234",
      "lat": 19.1662,
      "lng": 72.9951,
      "delivery_date": "2026-04-29",
      "preferred_slot": "SLOT_10_12",
      "predicted_slot": "10_12",
      "address_label": "Sector 3, Airoli"
    },
    {
      "shipment_id": "7c8d6d9b-209f-4ce4-8f86-9c81fd0d2002",
      "tracking_number": "SP-EFGH5678",
      "lat": 19.1671,
      "lng": 72.9963,
      "delivery_date": "2026-04-29",
      "preferred_slot": "12_02",
      "predicted_slot": "12_02",
      "address_label": "Sector 4, Airoli"
    }
  ],
  "routing_config": {
    "radius_km": 3.0,
    "min_parcels_per_beat": 3,
    "orphan_assignment_radius_km": 5.0
  },
  "beat_bindings": [
    {
      "cluster_id": 0,
      "beat_id": "cb4ec7cc-762e-4460-88d7-d2db1f7cc001",
      "beat_code": "AIROLI-BEAT-01",
      "assigned_postman_id": "c9d45331-5519-4d1f-9710-0b647b2af001",
      "vehicle_label": "MH-01-POST-12"
    }
  ],
  "timezone": "Asia/Kolkata",
  "consider_traffic": true,
  "populate_polylines": true
}
```

Response shape:

```json
{
  "office_id": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111",
  "assigned_parcels": [],
  "beat_summaries": [],
  "beat_routes": [
    {
      "cluster_id": 0,
      "beat_key": "3f043f70-0ea8-4e39-b1f9-53d5a3e2c111:BEAT:0",
      "route": {}
    }
  ]
}
```


## Slot Handling

The routing API accepts both Spring-style and wire-style slot values:

```text
SLOT_10_12 -> 10_12
SLOT_12_02 -> 12_02
SLOT_02_04 -> 02_04
SLOT_04_06 -> 04_06
```


## Expected Spring Boot Integration

Spring Boot should usually:

1. Read office coordinates from its `PostOffice` table
2. Read assigned postman and beat metadata from its beat/postman tables
3. Build the request payload for FastAPI
4. Store the returned `beat_routes`, `stops`, `metrics`, `polyline`, and `raw_response` in PostgreSQL
5. Use the stored route data to drive the postman app


## Recommended Fields To Persist In PostgreSQL

For each optimized beat route, store at least:

1. `office_id`
2. `beat_id`
3. `beat_code`
4. `assigned_postman_id`
5. `vehicle_label`
6. `polyline`
7. `stops`
8. `metrics`
9. `raw_response`
10. `planned_at`


## Notes and Constraints

1. `optimize-beat-route` expects all shipments in that request to share the same `delivery_date`.
2. If Google credentials are missing, route optimization endpoints will fail with configuration errors.
3. Beat clustering is office-scoped. Do not mix shipments from different post offices in one route-planning request.
4. The API currently assumes one postman per beat.


## Main Files

Routing endpoints:

[api/routing.py](D:/smartpost-web/smartpost-ai/api/routing.py)

Clustering logic:

[api/services/routing_service.py](D:/smartpost-web/smartpost-ai/api/services/routing_service.py)

Google route optimization integration:

[api/services/route_optimization_service.py](D:/smartpost-web/smartpost-ai/api/services/route_optimization_service.py)

Schemas:

[schemas/routing_models.py](D:/smartpost-web/smartpost-ai/schemas/routing_models.py)
