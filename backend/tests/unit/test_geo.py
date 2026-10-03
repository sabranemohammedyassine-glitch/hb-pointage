import math

import pytest

from app.engine.geo import Fix, Geofence, check, haversine_m
from app.modules.org.models import Site
from app.modules.punch.service import choose_site

RABAT = (34.020882, -6.841650)
CASABLANCA = (33.573110, -7.589843)


def test_haversine_matches_equirectangular_approximation() -> None:
    # Independent check: over ~85 km the flat-earth approximation is within 0.1 %.
    lat = math.radians((RABAT[0] + CASABLANCA[0]) / 2)
    dx = math.radians(CASABLANCA[1] - RABAT[1]) * math.cos(lat)
    dy = math.radians(CASABLANCA[0] - RABAT[0])
    approx = 6_371_000 * math.hypot(dx, dy)
    assert haversine_m(*RABAT, *CASABLANCA) == pytest.approx(approx, rel=0.001)
    assert 85_000 < haversine_m(*RABAT, *CASABLANCA) < 85_500


def test_haversine_zero_and_symmetric() -> None:
    assert haversine_m(*RABAT, *RABAT) == 0
    assert haversine_m(*RABAT, *CASABLANCA) == pytest.approx(haversine_m(*CASABLANCA, *RABAT))


def test_small_offset_about_111_m_per_millidegree_latitude() -> None:
    assert haversine_m(34.0, -6.8, 34.001, -6.8) == pytest.approx(111.2, abs=0.5)


FENCE = Geofence(lat=RABAT[0], lng=RABAT[1], radius_m=100)


def test_inside_on_centre() -> None:
    r = check(FENCE, Fix(*RABAT, accuracy_m=10))
    assert r.status == "INSIDE" and r.inside and r.distance_m == 0


def test_boundary_is_inside() -> None:
    # ~99.6 m north of the centre
    r = check(FENCE, Fix(RABAT[0] + 0.000896, RABAT[1], 5))
    assert r.distance_m is not None and 99 < r.distance_m <= 100
    assert r.inside


def test_outside() -> None:
    r = check(FENCE, Fix(RABAT[0] + 0.003, RABAT[1], 5))
    assert r.status == "OUT_OF_ZONE"
    assert r.distance_m == pytest.approx(333.6, abs=1)


def test_gps_unavailable() -> None:
    assert check(FENCE, None).status == "GPS_UNAVAILABLE"


def test_accuracy_threshold() -> None:
    assert check(FENCE, Fix(*RABAT, accuracy_m=80), max_accuracy_m=50).status == "GPS_INACCURATE"
    assert check(FENCE, Fix(*RABAT, accuracy_m=None), max_accuracy_m=50).status == (
        "GPS_INACCURATE"
    )
    assert check(FENCE, Fix(*RABAT, accuracy_m=80)).status == "INSIDE"  # check disabled


def _site(id_: int, lat: float, lng: float, radius: int = 100) -> Site:
    return Site(id=id_, name=f"S{id_}", lat=lat, lng=lng, radius_m=radius)


def test_choose_site_prefers_site_containing_fix() -> None:
    big = _site(1, RABAT[0] + 0.004, RABAT[1], radius=1000)  # contains the fix, farther centre
    near = _site(2, RABAT[0] + 0.0015, RABAT[1], radius=100)  # nearer centre, fix outside
    match = choose_site([near, big], Fix(*RABAT, 10), hint=None)
    assert match.site.id == 1 and match.geo.inside


def test_choose_site_nearest_when_outside_all() -> None:
    far = _site(1, *CASABLANCA)
    near = _site(2, RABAT[0] + 0.01, RABAT[1])
    match = choose_site([far, near], Fix(*RABAT, 10), hint=None)
    assert match.site.id == 2 and match.geo.status == "OUT_OF_ZONE"


def test_choose_site_without_gps_uses_hint_then_first() -> None:
    a, b = _site(1, *RABAT), _site(2, *CASABLANCA)
    assert choose_site([a, b], None, hint=2).site.id == 2
    assert choose_site([a, b], None, hint=99).site.id == 1
