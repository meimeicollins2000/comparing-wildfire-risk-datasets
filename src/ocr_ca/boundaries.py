from __future__ import annotations

from typing import Any, Dict

import geopandas as gpd


def load_california_boundary(config: Dict[str, Any]) -> gpd.GeoDataFrame:
    boundaries = config["boundaries"]
    gdf = gpd.read_file(boundaries["ca_boundary_url"])
    filter_field = boundaries["ca_boundary_filter_field"]
    filter_value = boundaries["ca_boundary_filter_value"]
    gdf = gdf[gdf[filter_field] == filter_value]
    return gdf
