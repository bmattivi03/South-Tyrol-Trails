import uuid

from sqlalchemy import (
    ARRAY, Boolean, Column, DateTime, Float, ForeignKey,
    String, Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import declarative_base
from sqlalchemy.sql import func
from geoalchemy2 import Geometry
from pgvector.sqlalchemy import Vector

Base = declarative_base()


class Activity(Base):
    __tablename__ = "activity"

    id = Column(String, primary_key=True)
    kind = Column(String, nullable=False, index=True)
    source = Column(String, nullable=False)
    title = Column(JSONB, nullable=False)
    description = Column(JSONB)
    length_km = Column(Float)
    difficulty = Column(String)
    elevation_gain = Column(Float)
    geom = Column(Geometry("GEOMETRY", srid=4326), nullable=False)
    geom_simplified = Column(Geometry("GEOMETRY", srid=4326))
    cities = Column(ARRAY(String))
    tags = Column(ARRAY(String), index=True)
    raw = Column(JSONB)
    fetched_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    embedding = Column(Vector(1536))


class POI(Base):
    __tablename__ = "poi"

    id = Column(String, primary_key=True)
    category = Column(String, nullable=False, index=True)
    title = Column(JSONB)
    geom = Column(Geometry("POINT", srid=4326), nullable=False)
    tags = Column(ARRAY(String))
    contact = Column(JSONB)
    raw = Column(JSONB)
    fetched_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ActivityPOI(Base):
    __tablename__ = "activity_poi"

    activity_id = Column(String, ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    poi_id = Column(String, ForeignKey("poi.id", ondelete="CASCADE"), primary_key=True)
    distance_m = Column(Float, nullable=False)


class User(Base):
    __tablename__ = "app_user"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, server_default="true", nullable=False)
    is_superuser = Column(Boolean, server_default="false", nullable=False)
    is_verified = Column(Boolean, server_default="false", nullable=False)
    oauth_provider = Column(String)
    locale = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SavedActivity(Base):
    __tablename__ = "saved_activity"

    user_id = Column(UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True)
    activity_id = Column(String, ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    saved_at = Column(DateTime(timezone=True), server_default=func.now())


class SavedRoute(Base):
    __tablename__ = "saved_route"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"), nullable=False)
    name = Column(String)
    geom = Column(Geometry("LINESTRING", srid=4326))
    route_metadata = Column("metadata", JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
