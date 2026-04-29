import folium
from folium import plugins
from math import radians, cos, sin, asin, sqrt
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

# 1. Setup our Data for One Delivery Beat (e.g., Sector 3/4 area)
# Time windows are in minutes from the start of the shift (e.g., 0 = 9:00 AM)
# Format: [Ready_Time, Due_Time]
DATA = {
    "locations": [
        {"id": "PO", "lat": 19.1515, "lng": 72.9926, "tw": [0, 480]}, # 0: Post Office (9 AM to 5 PM)
        {"id": "IND-001", "lat": 19.1561, "lng": 72.9851, "tw": [30, 90]},  # 1: 9:30 AM - 10:30 AM
        {"id": "IND-002", "lat": 19.1575, "lng": 72.9845, "tw": [60, 120]}, # 2: 10:00 AM - 11:00 AM
        {"id": "IND-003", "lat": 19.1582, "lng": 72.9860, "tw": [0, 480]},  # 3: Anytime
        {"id": "IND-004", "lat": 19.1555, "lng": 72.9872, "tw": [120, 180]},# 4: 11:00 AM - 12:00 PM
        {"id": "IND-005", "lat": 19.1540, "lng": 72.9865, "tw": [0, 480]},  # 5: Anytime
    ],
    "num_vehicles": 1,
    "depot": 0, # Index of the Post Office
    "vehicle_speed_kmh": 15, # Average speed in Airoli traffic
    "service_time_min": 5 # 5 mins to deliver the parcel
}

# 2. Utility: Haversine Distance & Time Calculation
def calculate_time_matrix(locations, speed_kmh, service_time):
    matrix = []
    for i in range(len(locations)):
        row = []
        for j in range(len(locations)):
            if i == j:
                row.append(0)
                continue
            
            lon1, lat1 = radians(locations[i]["lng"]), radians(locations[i]["lat"])
            lon2, lat2 = radians(locations[j]["lng"]), radians(locations[j]["lat"])
            dlon, dlat = lon2 - lon1, lat2 - lat1
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            distance_km = 2 * asin(sqrt(a)) * 6371
            
            travel_time_min = (distance_km / speed_kmh) * 60
            # Total time to go from i to j includes travel + service time at j
            row.append(int(travel_time_min + service_time))
        matrix.append(row)
    return matrix

def solve_vrptw():
    # 3. Initialize OR-Tools Model
    time_matrix = calculate_time_matrix(DATA["locations"], DATA["vehicle_speed_kmh"], DATA["service_time_min"])
    manager = pywrapcp.RoutingIndexManager(len(DATA["locations"]), DATA["num_vehicles"], DATA["depot"])
    routing = pywrapcp.RoutingModel(manager)

    # 4. Create and register the Time Callback
    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return time_matrix[from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # 5. Add Time Window Constraints
    routing.AddDimension(
        transit_callback_index,
        30,  # allow waiting time of 30 mins if postman arrives too early
        480, # maximum time per vehicle (8 hour shift)
        False, # Don't force start cumul to zero
        "Time"
    )
    time_dimension = routing.GetDimensionOrDie("Time")

    # Add time windows for each location
    for location_idx, location in enumerate(DATA["locations"]):
        index = manager.NodeToIndex(location_idx)
        time_dimension.CumulVar(index).SetRange(location["tw"][0], location["tw"][1])

    # 6. Solve
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    
    solution = routing.SolveWithParameters(search_parameters)

    # 7. Extract Solution for Mapping
    if not solution:
        print("No solution found! Time windows might be impossible to meet.")
        return None

    route_indices = []
    arrival_times = []
    index = routing.Start(0)
    
    while not routing.IsEnd(index):
        node_index = manager.IndexToNode(index)
        route_indices.append(node_index)
        time_var = time_dimension.CumulVar(index)
        arrival_times.append(solution.Min(time_var))
        index = solution.Value(routing.NextVar(index))
        
    # Add the return to depot
    route_indices.append(manager.IndexToNode(index))
    arrival_times.append(solution.Min(time_dimension.CumulVar(index)))

    return route_indices, arrival_times

# 8. Generate Folium Map
def generate_vrptw_map():
    result = solve_vrptw()
    if not result: return
    
    route_indices, arrival_times = result
    locations = DATA["locations"]
    
    m = folium.Map(location=[locations[0]["lat"], locations[0]["lng"]], zoom_start=15)
    
    path_coords = []
    
    # Plot markers
    for idx in range(len(locations)):
        loc = locations[idx]
        
        # Format the time window for display
        tw_start = f"09:{loc['tw'][0]:02d}" if loc['tw'][0] < 60 else f"{9 + loc['tw'][0]//60:02d}:{loc['tw'][0]%60:02d}"
        tw_end = f"09:{loc['tw'][1]:02d}" if loc['tw'][1] < 60 else f"{9 + loc['tw'][1]//60:02d}:{loc['tw'][1]%60:02d}"
        
        if idx == 0:
            folium.Marker(
                [loc["lat"], loc["lng"]], 
                popup="<b>Airoli Post Office</b>", 
                icon=folium.Icon(color="darkpurple", icon="building", prefix="fa")
            ).add_to(m)
        else:
            # Find when the postman actually arrives at this parcel
            step_in_route = route_indices.index(idx)
            arrival_min = arrival_times[step_in_route]
            arr_time_str = f"09:{arrival_min:02d}" if arrival_min < 60 else f"{9 + arrival_min//60:02d}:{arrival_min%60:02d}"

            popup_html = f"""
                <b>{loc['id']}</b><br>
                Predicted Slot: {tw_start} - {tw_end}<br>
                <b>Expected Arrival: {arr_time_str} AM</b>
            """
            folium.Marker(
                [loc["lat"], loc["lng"]], 
                popup=popup_html,
                icon=folium.Icon(color="red", icon="envelope", prefix="fa")
            ).add_to(m)

    # Build coordinate path in the exact order the solver decided
    for node_idx in route_indices:
        path_coords.append([locations[node_idx]["lat"], locations[node_idx]["lng"]])

    # Animate the route
    plugins.AntPath(
        locations=path_coords,
        color="blue",
        weight=5,
        opacity=0.8,
        dash_array=[15, 20],
        delay=1000,
        tooltip="VRPTW Optimized Route"
    ).add_to(m)

    m.save("airoli_vrptw_simulation.html")
    print("Success! Open 'airoli_vrptw_simulation.html' to see the time-window optimized route.")

if __name__ == "__main__":
    generate_vrptw_map()