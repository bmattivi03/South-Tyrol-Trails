TARGET_PLACES = [
    {"name": "Bolzano", "lat": 46.49830, "lon": 11.35476},
    {"name": "Merano", "lat": 46.67018, "lon": 11.15940},
    {"name": "Vipiteno", "lat": 46.89530, "lon": 11.43310},
    {"name": "Brixen", "lat": 46.71587, "lon": 11.65716},
    {"name": "Plan de Corones", "lat": 46.73800, "lon": 11.95590},
    {"name": "Val Gardena", "lat": 46.56800, "lon": 11.70700},
    {"name": "Obereggen", "lat": 46.36900, "lon": 11.70880},
    {"name": "Val Pusteria", "lat": 46.73200, "lon": 12.21800},
]

ENRICHMENT_CONFIG = {
    "gastronomy": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "eating drinking",
        "distance_m": 300,
    },
    "parks": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "parks",
        "distance_m": 400,
    },
    "castles": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "castles",
        "distance_m": 800,
    },
    "churches": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "churches chapels religious centres",
        "distance_m": 500,
    },
    "water_points": {
        "endpoint": "ODHActivityPoi",
        "tagfilter": "refill points for drinking water",
        "distance_m": 500,
    },
    "accommodations": {
        "endpoint": "Accommodation",
        "distance_m": 500,
        "min_route_length_km": 50,
    },
}

CITY_RADIUS_KM = 30
