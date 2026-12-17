"""Explicit academic period boundaries.

Semester and annual forecast views end on real calendar dates taken from an
academic calendar, never on arbitrary 180/365-day offsets.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


class CalendarError(ValueError):
    """The calendar is invalid or does not cover the as-of date."""


@dataclass(frozen=True)
class Term:
    name: str
    start: date
    end: date  # inclusive last day of the term


@dataclass(frozen=True)
class AcademicCalendar:
    key: str
    name: str
    year_label: str
    year_start: date
    year_end: date  # inclusive last day of the academic year
    terms: tuple[Term, ...]

    def validate(self) -> None:
        if self.year_start >= self.year_end:
            raise CalendarError("academic year start must be before academic year end")
        if not self.terms:
            raise CalendarError("calendar needs at least one term")
        previous_end = None
        for term in self.terms:
            if term.start >= term.end:
                raise CalendarError(f"term '{term.name}' must start before it ends")
            if term.start < self.year_start or term.end > self.year_end:
                raise CalendarError(
                    f"term '{term.name}' ({term.start}..{term.end}) must fall inside "
                    f"the academic year ({self.year_start}..{self.year_end})"
                )
            if previous_end is not None and term.start <= previous_end:
                raise CalendarError("terms must be in date order and must not overlap")
            previous_end = term.end

    def term_for(self, as_of: date) -> Term:
        """The term used for the semester view.

        Rule: the term in which the as-of date falls (start <= as_of < end).
        If the as-of date is in a break, or is a term's last day, the next term
        that ends after the as-of date is used.
        """
        self.validate()
        if not (self.year_start <= as_of < self.year_end):
            raise CalendarError(
                f"as-of date {as_of.isoformat()} is outside academic year "
                f"{self.year_label} ({self.year_start.isoformat()} to "
                f"{self.year_end.isoformat()}); choose a calendar that covers it"
            )
        for term in self.terms:
            if as_of < term.end:
                return term
        raise CalendarError(
            f"no term in {self.year_label} ends after the as-of date "
            f"{as_of.isoformat()}; choose the next academic year's calendar"
        )


def _d(text: str) -> date:
    return date.fromisoformat(text)


# Synthetic example calendars. Replace with the institution's own published
# calendar (or use the custom fields on the form) before relying on figures.
PRESETS: dict[str, AcademicCalendar] = {
    cal.key: cal
    for cal in (
        AcademicCalendar(
            key="ay2025-26",
            name="Example semester calendar, AY 2025-26",
            year_label="AY 2025-26",
            year_start=_d("2025-07-01"),
            year_end=_d("2026-06-30"),
            terms=(
                Term("Fall 2025", _d("2025-08-25"), _d("2025-12-19")),
                Term("Spring 2026", _d("2026-01-12"), _d("2026-05-08")),
                Term("Summer 2026", _d("2026-05-18"), _d("2026-06-26")),
            ),
        ),
        AcademicCalendar(
            key="ay2026-27",
            name="Example semester calendar, AY 2026-27",
            year_label="AY 2026-27",
            year_start=_d("2026-07-01"),
            year_end=_d("2027-06-30"),
            terms=(
                Term("Fall 2026", _d("2026-08-24"), _d("2026-12-18")),
                Term("Spring 2027", _d("2027-01-11"), _d("2027-05-07")),
                Term("Summer 2027", _d("2027-05-17"), _d("2027-06-25")),
            ),
        ),
        AcademicCalendar(
            key="ay2027-28",
            name="Example semester calendar, AY 2027-28",
            year_label="AY 2027-28",
            year_start=_d("2027-07-01"),
            year_end=_d("2028-06-30"),
            terms=(
                Term("Fall 2027", _d("2027-08-23"), _d("2027-12-17")),
                Term("Spring 2028", _d("2028-01-10"), _d("2028-05-05")),
                Term("Summer 2028", _d("2028-05-15"), _d("2028-06-23")),
            ),
        ),
    )
}

for _cal in PRESETS.values():
    _cal.validate()


def custom_calendar(
    term_name: str,
    term_start: date,
    term_end: date,
    year_start: date,
    year_end: date,
) -> AcademicCalendar:
    """A one-term calendar built from operator-entered boundaries."""
    name = (term_name or "").strip() or "Custom term"
    cal = AcademicCalendar(
        key="custom",
        name=f"Custom calendar ({name})",
        year_label=f"{year_start.isoformat()} to {year_end.isoformat()}",
        year_start=year_start,
        year_end=year_end,
        terms=(Term(name, term_start, term_end),),
    )
    cal.validate()
    return cal
