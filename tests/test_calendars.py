from datetime import date

import pytest

from forecast_tool.calendars import PRESETS, CalendarError, custom_calendar

CAL = PRESETS["ay2026-27"]


def test_term_in_session():
    assert CAL.term_for(date(2026, 10, 15)).name == "Fall 2026"
    assert CAL.term_for(date(2026, 8, 24)).name == "Fall 2026"  # first day


def test_term_last_day_and_break_roll_to_next_term():
    assert CAL.term_for(date(2026, 12, 18)).name == "Spring 2027"  # last day of Fall
    assert CAL.term_for(date(2026, 12, 25)).name == "Spring 2027"  # winter break
    assert CAL.term_for(date(2026, 7, 1)).name == "Fall 2026"  # before first term


def test_outside_year_is_an_error():
    with pytest.raises(CalendarError, match="outside academic year"):
        CAL.term_for(date(2027, 6, 30))  # year end itself leaves an empty annual window
    with pytest.raises(CalendarError, match="outside academic year"):
        CAL.term_for(date(2026, 6, 30))


def test_after_last_term_is_an_error():
    with pytest.raises(CalendarError, match="no term"):
        CAL.term_for(date(2027, 6, 26))


def test_presets_are_valid_and_explicit():
    for cal in PRESETS.values():
        cal.validate()
        assert cal.year_end > cal.year_start


def test_custom_calendar_validation():
    cal = custom_calendar("Spring", date(2027, 1, 11), date(2027, 5, 7), date(2026, 7, 1), date(2027, 6, 30))
    assert cal.term_for(date(2027, 2, 1)).end == date(2027, 5, 7)
    with pytest.raises(CalendarError):
        custom_calendar("X", date(2027, 5, 7), date(2027, 1, 11), date(2026, 7, 1), date(2027, 6, 30))
    with pytest.raises(CalendarError):
        custom_calendar("X", date(2027, 1, 11), date(2027, 8, 7), date(2026, 7, 1), date(2027, 6, 30))
    with pytest.raises(CalendarError):
        custom_calendar("X", date(2027, 1, 11), date(2027, 5, 7), date(2027, 6, 30), date(2026, 7, 1))
