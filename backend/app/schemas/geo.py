"""Pydantic schemas for geospatial road network and critical asset responses."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class RoadProperties(BaseModel):
    id: UUID
    osm_way_id: int
    name: Optional[str] = None
    highway_type: str
    surface: Optional[str] = None
    lanes: Optional[int] = None
    oneway: bool
    maxspeed: Optional[str] = None
    length_meters: Optional[float] = None
    accessibility_status: str
    data_source: str
    source_updated_at: Optional[datetime] = None


class GeoJSONGeometry(BaseModel):
    type: str
    coordinates: Any


class RoadFeature(BaseModel):
    type: str = "Feature"
    geometry: GeoJSONGeometry
    properties: RoadProperties


class FeatureCollectionMetadata(BaseModel):
    source: str
    attribution: str
    last_updated: Optional[datetime] = None
    total_count: int
    returned_count: int


class RoadFeatureCollection(BaseModel):
    type: str = "FeatureCollection"
    metadata: FeatureCollectionMetadata
    features: list[RoadFeature]


class AssetProperties(BaseModel):
    id: UUID
    osm_id: Optional[int] = None
    osm_type: Optional[str] = None
    name: str
    category: str
    address: Optional[str] = None
    exposure_status: str
    data_source: str
    source_updated_at: Optional[datetime] = None


class AssetFeature(BaseModel):
    type: str = "Feature"
    geometry: GeoJSONGeometry
    properties: AssetProperties


class AssetFeatureCollection(BaseModel):
    type: str = "FeatureCollection"
    metadata: FeatureCollectionMetadata
    features: list[AssetFeature]
