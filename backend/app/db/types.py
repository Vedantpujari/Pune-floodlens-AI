"""Dialect-aware spatial column type (PostGIS Geometry on PostgreSQL, WKT on SQLite)."""

from typing import Any

from geoalchemy2 import Geometry
from geoalchemy2.shape import from_shape, to_shape
from shapely import wkt as shapely_wkt
from shapely.geometry.base import BaseGeometry
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator


class SpatialGeometry(TypeDecorator):
    """Stores PostGIS Geometry(SRID=4326) in PostgreSQL and WKT Text in SQLite."""

    impl = Text
    cache_ok = True

    def __init__(self, geometry_type: str = "GEOMETRY", srid: int = 4326) -> None:
        super().__init__()
        self.geometry_type = geometry_type
        self.srid = srid

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(
                Geometry(geometry_type=self.geometry_type, srid=self.srid, spatial_index=True)
            )
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Any, dialect):
        if value is None:
            return None
        if isinstance(value, BaseGeometry):
            geom = value
        elif isinstance(value, str):
            geom = shapely_wkt.loads(value)
        else:
            return value

        if dialect.name == "postgresql":
            return from_shape(geom, srid=self.srid)
        return geom.wkt

    def process_result_value(self, value: Any, dialect):
        if value is None:
            return None
        if isinstance(value, BaseGeometry):
            return value
        if dialect.name == "postgresql":
            return to_shape(value)
        if isinstance(value, str):
            return shapely_wkt.loads(value)
        return value
