import httpx
import asyncio
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

BASE_URL = "https://tourism.api.opendatahub.com/v1"

class ODHClient:
    def __init__(self, timeout: int = 60):
        self.timeout = timeout

    async def fetch_all_items(
        self, 
        endpoint: str, 
        params: Dict[str, Any] = None, 
        page_size: int = 200
    ) -> List[Dict[str, Any]]:
        if params is None:
            params = {}
        
        params["pagesize"] = page_size
        params["pagenumber"] = 1
        
        all_items = []
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # Fetch first page to get total pages
            response = await client.get(f"{BASE_URL}/{endpoint}", params=params)
            response.raise_for_status()
            data = response.json()
            
            items = data.get("Items", [])
            all_items.extend(items)
            
            total_pages = data.get("TotalPages", 1)
            total_results = data.get("TotalResults", 0)
            
            logger.info(f"Fetching {endpoint} with params {params}. Total results: {total_results}, Total pages: {total_pages}")
            
            # Fetch remaining pages
            tasks = []
            for page in range(2, total_pages + 1):
                p = params.copy()
                p["pagenumber"] = page
                tasks.append(client.get(f"{BASE_URL}/{endpoint}", params=p))
            
            if tasks:
                responses = await asyncio.gather(*tasks)
                for r in responses:
                    r.raise_for_status()
                    all_items.extend(r.json().get("Items", []))
                    
        return all_items

    async def get_spatial_data(self, tagfilter: str = None) -> List[Dict[str, Any]]:
        params = {}
        if tagfilter:
            params["tagfilter"] = tagfilter
        return await self.fetch_all_items("SpatialData", params)

    async def get_activities_poi(self, tagfilter: str = None, polygon: str = None) -> List[Dict[str, Any]]:
        params = {}
        if tagfilter:
            params["tagfilter"] = tagfilter
        if polygon:
            params["polygon"] = polygon
        return await self.fetch_all_items("ODHActivityPoi", params)

    async def get_accommodations(self, polygon: str = None) -> List[Dict[str, Any]]:
        params = {}
        if polygon:
            params["polygon"] = polygon
        return await self.fetch_all_items("Accommodation", params)
