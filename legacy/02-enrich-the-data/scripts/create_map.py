import json
from pathlib import Path
import folium
from folium.plugins import MarkerCluster
from shapely.wkt import loads as load_wkt

# Import common constants and functions
import sys
sys.path.append(str(Path(__file__).resolve().parent))
from common import (
    DATA_DIR,
    ENRICHED_TRACKS_FILE,
    ENRICHMENT_CONFIG,
    load_json,
    track_title,
    poi_title
)

def create_map():
    print(f"Loading data...")
    if not ENRICHED_TRACKS_FILE.exists():
        print("Error: enriched_tracks.json not found.")
        return

    tracks = load_json(ENRICHED_TRACKS_FILE)
    
    # BALANCED LIMITS (High quality but fast)
    MAX_TRACKS = 500
    MAX_POIS_PER_CAT = 300
    tracks = tracks[:MAX_TRACKS]
    
    all_lats = []
    all_lons = []
    for track in tracks:
        pos = (track.get("Geo") or {}).get("position") or {}
        lat, lon = pos.get("Latitude"), pos.get("Longitude")
        if lat and lon:
            all_lats.append(lat)
            all_lons.append(lon)
    
    center_lat = sum(all_lats) / len(all_lats) if all_lats else 46.5
    center_lon = sum(all_lons) / len(all_lons) if all_lons else 11.4
    
    # prefer_canvas=True is key for performance with many lines
    m = folium.Map(location=[center_lat, center_lon], zoom_start=11, 
                   control_scale=True, prefer_canvas=True)
    
    # Layers
    tracks_group = folium.FeatureGroup(name="Hike Tracks (Top 500)")
    
    # Categories for POIs with MarkerClusters
    poi_clusters = {}
    cat_counts = {}
    for cat in ENRICHMENT_CONFIG.keys():
        poi_clusters[cat] = MarkerCluster(name=cat.replace("_", " ").title(), show=False)
        cat_counts[cat] = 0
    
    added_pois = set()

    print(f"Adding tracks and matching POIs...")
    for track in tracks:
        # 1. Draw Track
        geo_track = (track.get("Geo") or {}).get("track") or {}
        wkt = geo_track.get("Geometry")
        if wkt:
            try:
                geom = load_wkt(wkt)
                title = (track.get("TrackTitle") or "Hike").replace("'", "").replace("\"", "")
                
                # Popup with some styling
                p_html = f"<b>{title}</b><br>Length: {track.get('RouteLengthKm', 0):.2f} km"
                
                if geom.geom_type == 'LineString':
                    coords = [[lat, lon] for lon, lat in geom.coords]
                    folium.PolyLine(coords, color="#3388ff", weight=4, opacity=0.6, 
                                   tooltip=title, popup=folium.Popup(p_html, max_width=250)).add_to(tracks_group)
                elif geom.geom_type == 'MultiLineString':
                    for line in geom.geoms:
                        coords = [[lat, lon] for lon, lat in line.coords]
                        folium.PolyLine(coords, color="#3388ff", weight=4, opacity=0.6, 
                                       tooltip=title, popup=folium.Popup(p_html, max_width=250)).add_to(tracks_group)
            except: pass

        # 2. Add POIs
        matches = track.get("EnrichmentMatches", {})
        for cat, poi_list in matches.items():
            cluster = poi_clusters.get(cat)
            if not cluster: continue
            
            for poi in poi_list:
                if cat_counts[cat] >= MAX_POIS_PER_CAT: break
                poi_id = poi.get("Id")
                if poi_id in added_pois: continue
                
                lat, lon = poi.get("Latitude"), poi.get("Longitude")
                if lat and lon:
                    p_title = (poi.get("Title") or "POI").replace("'", "").replace("\"", "")
                    
                    icon_cfg = {
                        "gastronomy": ("orange", "cutlery"),
                        "accommodations": ("green", "home"),
                        "castles": ("purple", "fort-awesome"),
                        "churches": ("cadetblue", "place-of-worship"),
                        "parks": ("darkgreen", "tree"),
                        "water_points": ("blue", "tint")
                    }.get(cat, ("gray", "info-sign"))

                    folium.Marker(
                        location=[lat, lon],
                        popup=f"<b>{p_title}</b><br>Type: {cat}<br>Dist: {poi.get('DistanceToTrackMeters', 0)}m",
                        tooltip=p_title,
                        icon=folium.Icon(color=icon_cfg[0], icon=icon_cfg[1], prefix='fa')
                    ).add_to(cluster)
                    
                    added_pois.add(poi_id)
                    cat_counts[cat] += 1

    tracks_group.add_to(m)
    for c in poi_clusters.values():
        c.add_to(m)
    
    folium.LayerControl().add_to(m)
    
    output_path = DATA_DIR.parent / "enriched_hikes_map.html"
    print(f"Saving high-quality map to {output_path}...")
    m.save(str(output_path))
    print("Done!")

if __name__ == "__main__":
    create_map()
