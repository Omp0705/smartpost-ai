from __future__ import annotations

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.metrics.pairwise import haversine_distances

from schemas.routing_models import AssignedParcel, BeatSummary, ParcelDTO, RoutingConfig


class RoutingService:
    EARTH_RADIUS_KM = 6371.0
    FALLBACK_CLUSTER_ID = 999

    def generate_clusters(
        self,
        parcels: list[ParcelDTO],
        config: RoutingConfig,
        office_id: str | None = None,
    ) -> list[AssignedParcel]:
        if not parcels:
            return []

        coords = np.array([[p.lat, p.lng] for p in parcels])
        coords_radians = np.radians(coords)
        eps_radians = config.radius_km / self.EARTH_RADIUS_KM
        orphan_radius_radians = config.orphan_assignment_radius_km / self.EARTH_RADIUS_KM

        db = DBSCAN(
            eps=eps_radians,
            min_samples=config.min_parcels_per_beat,
            algorithm="ball_tree",
            metric="haversine",
        )
        labels = db.fit_predict(coords_radians)

        parcel_assignments: dict[str, int] = {}
        orphans: list[dict[str, object]] = []

        for index, label in enumerate(labels):
            parcel_id = parcels[index].id
            if label == -1:
                orphans.append({"id": parcel_id, "coords": coords_radians[index]})
            else:
                parcel_assignments[parcel_id] = int(label)

        if parcel_assignments and orphans:
            core_indices = [index for index, label in enumerate(labels) if label != -1]
            core_coords_radians = coords_radians[core_indices]
            core_labels = labels[core_indices]

            for orphan in orphans:
                distances = haversine_distances([orphan["coords"]], core_coords_radians)[0]
                nearest_core_idx = int(np.argmin(distances))
                nearest_distance = float(distances[nearest_core_idx])

                if nearest_distance <= orphan_radius_radians:
                    assigned_cluster_label = int(core_labels[nearest_core_idx])
                    parcel_assignments[str(orphan["id"])] = assigned_cluster_label

        results: list[AssignedParcel] = []
        for parcel in parcels:
            final_cluster = parcel_assignments.get(parcel.id, self.FALLBACK_CLUSTER_ID)
            results.append(
                AssignedParcel(
                    id=parcel.id,
                    lat=parcel.lat,
                    lng=parcel.lng,
                    cluster_id=final_cluster,
                    beat_key=self.build_beat_key(office_id, final_cluster),
                )
            )

        return results

    def summarize_assignments(self, assignments: list[AssignedParcel]) -> list[BeatSummary]:
        grouped: dict[int, list[AssignedParcel]] = {}
        for parcel in assignments:
            grouped.setdefault(parcel.cluster_id, []).append(parcel)

        summaries: list[BeatSummary] = []
        for cluster_id in sorted(grouped):
            parcels = grouped[cluster_id]
            centroid_lat = float(sum(parcel.lat for parcel in parcels) / len(parcels))
            centroid_lng = float(sum(parcel.lng for parcel in parcels) / len(parcels))
            summaries.append(
                BeatSummary(
                    cluster_id=cluster_id,
                    beat_key=parcels[0].beat_key,
                    shipment_count=len(parcels),
                    shipment_ids=[parcel.id for parcel in parcels],
                    centroid_lat=centroid_lat,
                    centroid_lng=centroid_lng,
                )
            )

        return summaries

    @staticmethod
    def build_beat_key(office_id: str | None, cluster_id: int) -> str:
        office_part = office_id or "UNSCOPED_OFFICE"
        return f"{office_part}:BEAT:{cluster_id}"
