"""Geofence check — DE-ENG-06 (SDD §9.6). Pure functions, no I/O."""

from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
from typing import Literal

EARTH_RADIUS_M = 6_371_000

GeoStatus = Literal["INSIDE", "OUT_OF_ZONE", "GPS_UNAVAILABLE", "GPS_INACCURATE"]


@dataclass(frozen=True)
class Fix:
    lat: float
    lng: float
    accuracy_m: float | None = None


@dataclass(frozen=True)
class Geofence:
    lat: float
    lng: float
    radius_m: float


@dataclass(frozen=True)
class GeoResult:
    status: GeoStatus
    distance_m: float | None = None

    @property
    def inside(self) -> bool:
        return self.status == "INSIDE"


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = radians(lat1), radians(lat2)
    dphi, dl = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dphi / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(a))


def check(fence: Geofence, fix: Fix | None, max_accuracy_m: float | None = None) -> GeoResult:
    """Classifies a GPS fix against a circular geofence.

    `max_accuracy_m` comes from the rule set (`gps_max_accuracy_m`); `None` disables the
    accuracy check (sprint 1, before rule sets exist).
    """
    if fix is None:
        return GeoResult("GPS_UNAVAILABLE")
    if max_accuracy_m is not None and (fix.accuracy_m is None or fix.accuracy_m > max_accuracy_m):
        return GeoResult("GPS_INACCURATE", haversine_m(fence.lat, fence.lng, fix.lat, fix.lng))
    d = haversine_m(fence.lat, fence.lng, fix.lat, fix.lng)
    return GeoResult("INSIDE" if d <= fence.radius_m else "OUT_OF_ZONE", d)
