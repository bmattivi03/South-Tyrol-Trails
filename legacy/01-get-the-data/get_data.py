import requests
import json
import time

BASE_URL = "https://tourism.api.opendatahub.com/v1"

def explore_distinct():
    """Task 1b: Discover unique Sources and TagIds."""
    print("--- Task 1b: Exploring Distinct Values ---")
    
    # Get distinct Sources
    try:
        source_resp = requests.get(f"{BASE_URL}/Distinct", params={"fields": "Source", "type": "spatialdata"})
        source_resp.raise_for_status()
        sources_raw = source_resp.json()
        sources = [s.get("Source") for s in sources_raw if "Source" in s]
        print(f"Distinct Sources ({len(sources)}): {sources}")
    except Exception as e:
        print(f"Error fetching sources: {e}")

    # Get distinct TagIds
    try:
        tags_resp = requests.get(f"{BASE_URL}/Distinct", params={"fields": "TagIds", "type": "spatialdata"})
        tags_resp.raise_for_status()
        tags_raw = tags_resp.json()
        
        all_tags = set()
        for t in tags_raw:
            val = t.get("TagIds")
            if val:
                # If val is a string representing a JSON array, parse it
                if val.startswith("["):
                    try:
                        parsed_tags = json.loads(val)
                        if isinstance(parsed_tags, list):
                            all_tags.update(parsed_tags)
                    except:
                        all_tags.add(val)
                else:
                    all_tags.add(val)
        
        tags = sorted(list(all_tags))
        print(f"Distinct Tags ({len(tags)}): {tags}")
    except Exception as e:
        print(f"Error fetching tags: {e}")
    print("\n")

def fetch_all_spatial_data(tagfilter=None, filename="spatialdata_all.json"):
    """Task 2: Fetch all SpatialData records with optional tagfilter and save locally."""
    suffix = f" (filter: {tagfilter})" if tagfilter else ""
    print(f"--- Task 2: Fetching All Spatial Data{suffix} ---")
    
    all_items = []
    current_page = 1
    total_pages = 1
    page_size = 200
    
    url = f"{BASE_URL}/SpatialData"
    params = {
        "pagesize": page_size
    }
    if tagfilter:
        params["tagfilter"] = tagfilter
    
    while current_page <= total_pages:
        print(f"Fetching page {current_page} of {total_pages}...", end="\r")
        params["pagenumber"] = current_page
        
        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            if current_page == 1:
                total_pages = data.get("TotalPages", 1)
                print(f"Total results: {data.get('TotalResults')}, Total pages: {total_pages}")

            items = data.get("Items", [])
            all_items.extend(items)
            current_page += 1
            time.sleep(0.1)
            
        except Exception as e:
            print(f"\nError on page {current_page}: {e}")
            break

    print(f"\nSuccessfully fetched {len(all_items)} total records.")
    
    output_file = f"01-get-the-data/{filename}"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_items, f, indent=2, ensure_ascii=False)
    
    print(f"Data saved to {output_file}")

if __name__ == "__main__":
    explore_distinct()
    # Scarica tutto (se non esiste già o se vuoi aggiornarlo)
    fetch_all_spatial_data()
    # Scarica solo hiking
    fetch_all_spatial_data(tagfilter="hiking", filename="spatialdata_hiking.json")
