import pytest
from app.services.booking import parse_local_datetime


def test_booking_times_are_converted_from_uk_local_time():
    value = parse_local_datetime("2030-01-15T12:00")
    assert value.isoformat() == "2030-01-15T12:00:00+00:00"


def test_nonexistent_dst_time_is_rejected():
    with pytest.raises(ValueError, match="does not exist"):
        parse_local_datetime("2030-03-31T01:30")


def test_ambiguous_dst_time_is_rejected():
    with pytest.raises(ValueError, match="occurs twice"):
        parse_local_datetime("2030-10-27T01:30")
