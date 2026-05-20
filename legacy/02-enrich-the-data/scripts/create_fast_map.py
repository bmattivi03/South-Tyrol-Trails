import json
from pathlib import Path
from shapely.wkt import loads as load_wkt

# Import common constants
import sys
sys.path.append(str(Path(__file__).resolve().parent))
from common import DATA_DIR, ENRICHED_TRACKS_FILE, load_json

def create_fast_map():
    if not ENRICHED_TRACKS_FILE.exists():
        print("Error: enriched_tracks.json not found.")
        return

    print("Loading enriched tracks...")
    tracks = load_json(ENRICHED_TRACKS_FILE)
    print(f"Loaded {len(tracks)} tracks total from {ENRICHED_TRACKS_FILE}")
    
    # Increase limit for "most of the data"
    MAX_TRACKS = 5000
    tracks = tracks[:MAX_TRACKS]
    
    map_data = {
        "tracks": [],
        "pois": []
    }
    
    added_pois = set()
    
    print(f"Processing {len(tracks)} tracks and matched POIs...")
    for track in tracks:
        # 1. Process Track Geometry
        geo_track = (track.get("Geo") or {}).get("track") or {}
        wkt = geo_track.get("Geometry")
        if wkt:
            try:
                geom = load_wkt(wkt)
                title = (track.get("TrackTitle") or "Hike").replace("'", "\\'")
                if geom.geom_type == 'LineString':
                    coords = [[lat, lon] for lon, lat in geom.coords]
                    map_data["tracks"].append({"title": title, "coords": coords})
                elif geom.geom_type == 'MultiLineString':
                    for line in geom.geoms:
                        coords = [[lat, lon] for lon, lat in line.coords]
                        map_data["tracks"].append({"title": title, "coords": coords})
            except: pass

        # 2. Process Matched POIs
        matches = track.get("EnrichmentMatches", {})
        for cat, poi_list in matches.items():
            for poi in poi_list:
                poi_id = poi.get("Id")
                if poi_id in added_pois: continue
                lat, lon = poi.get("Latitude"), poi.get("Longitude")
                if lat and lon:
                    map_data["pois"].append({
                        "title": (poi.get("Title") or "POI").replace("'", "\\'"),
                        "lat": lat, "lon": lon, "cat": cat,
                        "dist": poi.get("DistanceToTrackMeters", 0)
                    })
                    added_pois.add(poi_id)

    # HTML TEMPLATE
    html_template = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Enriched Hikes Map - Clean</title>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        body, html, #map {{ height: 100%; margin: 0; padding: 0; font-family: sans-serif; }}
        .legend {{ background: white; padding: 10px; line-height: 18px; color: #555; border-radius: 5px; box-shadow: 0 0 15px rgba(0,0,0,0.2); }}
        .legend i {{ width: 12px; height: 12px; float: left; margin-right: 8px; border-radius: 50%; opacity: 0.7; }}
        .header {{ position: absolute; top: 10px; left: 50px; z-index: 1000; background: white; padding: 5px 15px; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }}
    </style>
</head>
<body>
    <div class="header">
        <h2>Open Data Hub: Clean Enriched Hikes ({len(map_data["tracks"])} Tracks)</h2>
    </div>
    <div id="map"></div>
    <script>
        const data = {json.dumps(map_data)};
        const map = L.map('map', {{ preferCanvas: true }}).setView([46.5, 11.4], 10);
        
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '&copy; OpenStreetMap contributors'
        }}).addTo(map);

        const colors = {{
            "gastronomy": "#ff7800",
            "accommodations": "#2ecc71",
            "castles": "#9b59b6",
            "churches": "#3498db",
            "parks": "#27ae60",
            "water_points": "#34495e"
        }};

        data.tracks.forEach(t => {{
            L.polyline(t.coords, {{ color: '#007bff', weight: 3, opacity: 0.5 }})
             .bindTooltip(t.title)
             .addTo(map);
        }});

        data.pois.forEach(p => {{
            L.circleMarker([p.lat, p.lon], {{
                radius: 6,
                fillColor: colors[p.cat] || "#999",
                color: "#000",
                weight: 1,
                opacity: 1,
                fillOpacity: 0.8
            }})
            .bindPopup(`<b>${{p.title}}</b><br>Type: ${{p.cat}}<br>Dist: ${{p.dist}}m`)
            .bindTooltip(p.title)
            .addTo(map);
        }});

        const legend = L.control({{position: 'bottomright'}});
        legend.onAdd = function (m) {{
            const div = L.DomUtil.create('div', 'legend');
            div.innerHTML = '<h4>Categories</h4>';
            for (const [cat, color] of Object.entries(colors)) {{
                div.innerHTML += `<i style="background: ${{color}}"></i> ${{cat.replace('_', ' ').toUpperCase()}}<br>`;
            }}
            return div;
        }};
        legend.addTo(map);

        if (data.tracks.length > 0) {{
            const bounds = [];
            data.tracks.forEach(t => t.coords.forEach(c => bounds.push(c)));
            if (bounds.length > 0) map.fitBounds(bounds);
        }}
    </script>
</body>
</html>
"""
    output_path = DATA_DIR.parent / "fast_enriched_map.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_template)
    print(f"Saved cleaned map to {output_path}")

if __name__ == "__main__":
    create_fast_map()
