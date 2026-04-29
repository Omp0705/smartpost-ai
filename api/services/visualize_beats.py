import folium

# 1. Paste your FastAPI response data here
# I've included one point from each of our 3 Airoli clusters for brevity

assigned_parcels = [
    {
      "id": "IND-POST-001",
      "lat": 19.1491,
      "lng": 72.9901,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-002",
      "lat": 19.1495,
      "lng": 72.9906,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-003",
      "lat": 19.1502,
      "lng": 72.9898,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-004",
      "lat": 19.1488,
      "lng": 72.9912,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-005",
      "lat": 19.1505,
      "lng": 72.9905,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-006",
      "lat": 19.1499,
      "lng": 72.9892,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-007",
      "lat": 19.1485,
      "lng": 72.9908,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-008",
      "lat": 19.1493,
      "lng": 72.9915,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-009",
      "lat": 19.1508,
      "lng": 72.9895,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-010",
      "lat": 19.1489,
      "lng": 72.9899,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-011",
      "lat": 19.152,
      "lng": 72.992,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-012",
      "lat": 19.154,
      "lng": 72.994,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-013",
      "lat": 19.156,
      "lng": 72.996,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-014",
      "lat": 19.158,
      "lng": 72.998,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-015",
      "lat": 19.16,
      "lng": 73,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-016",
      "lat": 19.162,
      "lng": 73.002,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-017",
      "lat": 19.164,
      "lng": 73.004,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-018",
      "lat": 19.166,
      "lng": 73.006,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-019",
      "lat": 19.1665,
      "lng": 73.0065,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-020",
      "lat": 19.167,
      "lng": 73.007,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-021",
      "lat": 19.1668,
      "lng": 73.0055,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-022",
      "lat": 19.1675,
      "lng": 73.0062,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-023",
      "lat": 19.1662,
      "lng": 73.0075,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-024",
      "lat": 19.1672,
      "lng": 73.0058,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-025",
      "lat": 19.1669,
      "lng": 73.0068,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-026",
      "lat": 19.1678,
      "lng": 73.0065,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-027",
      "lat": 19.1664,
      "lng": 73.005,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-028",
      "lat": 19.1671,
      "lng": 73.0072,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-029",
      "lat": 19.1667,
      "lng": 73.0061,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-030",
      "lat": 19.135,
      "lng": 72.98,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-031",
      "lat": 19.1355,
      "lng": 72.9805,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-032",
      "lat": 19.136,
      "lng": 72.981,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-033",
      "lat": 19.1365,
      "lng": 72.9815,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-034",
      "lat": 19.175,
      "lng": 72.98,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-035",
      "lat": 19.176,
      "lng": 72.981,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-036",
      "lat": 19.1745,
      "lng": 72.979,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-037",
      "lat": 19.1755,
      "lng": 72.9805,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-038",
      "lat": 19.1765,
      "lng": 72.9815,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-039",
      "lat": 19.174,
      "lng": 72.9785,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-040",
      "lat": 19.1758,
      "lng": 72.9808,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-041",
      "lat": 19.1748,
      "lng": 72.9795,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-042",
      "lat": 19.1762,
      "lng": 72.9812,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-043",
      "lat": 19.1752,
      "lng": 72.9802,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-044",
      "lat": 19.1768,
      "lng": 72.9818,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-045",
      "lat": 19.185,
      "lng": 73.02,
      "cluster_id": 1
    },
    {
      "id": "IND-POST-046",
      "lat": 19.12,
      "lng": 72.96,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-047",
      "lat": 19.19,
      "lng": 72.95,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-048",
      "lat": 19.11,
      "lng": 73.01,
      "cluster_id": 0
    },
    {
      "id": "IND-POST-049",
      "lat": 19.18,
      "lng": 72.965,
      "cluster_id": 2
    },
    {
      "id": "IND-POST-050",
      "lat": 19.125,
      "lng": 73.005,
      "cluster_id": 0
    }
  ]


# 2. Define colors for different beats (clusters)
# Folium supports these standard colors: 'red', 'blue', 'green', 'purple', 'orange', 'darkred', etc.
CLUSTER_COLORS = {
    0: "red",
    1: "blue",
    2: "green",
    3: "purple",
    4: "orange",
    999: "black" # 999 is our fallback for unclustered/orphan parcels
}

def generate_map(parcels):
    if not parcels:
        print("No parcels to display.")
        return

    # 3. Calculate the center of the map based on average coordinates
    avg_lat = sum(p["lat"] for p in parcels) / len(parcels)
    avg_lng = sum(p["lng"] for p in parcels) / len(parcels)
    
    # Initialize the map centered on Airoli
    delivery_map = folium.Map(location=[avg_lat, avg_lng], zoom_start=14)

    # 4. Add a marker for every parcel
    for parcel in parcels:
        c_id = parcel["cluster_id"]
        
        # Pick a color based on the cluster_id (default to gray if we run out of colors)
        marker_color = CLUSTER_COLORS.get(c_id, "gray")
        
        # Create the popup text showing parcel ID and its assigned beat
        popup_text = f"Parcel: {parcel['id']}<br>Beat (Cluster): {c_id}"

        folium.Marker(
            location=[parcel["lat"], parcel["lng"]],
            popup=popup_text,
            tooltip=f"Click to see details ({parcel['id']})",
            icon=folium.Icon(color=marker_color, icon="envelope", prefix="fa") # 'fa' uses FontAwesome icons
        ).add_to(delivery_map)

    # 5. Save the map to an HTML file
    map_filename = "airoli_delivery_beats.html"
    delivery_map.save(map_filename)
    print(f"Success! Open '{map_filename}' in your web browser to view your delivery beats.")

# Run the visualizer
generate_map(assigned_parcels)