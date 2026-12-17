"""Render the standalone, offline HTML report.

The report is a single file: inline CSS, inline SVG icons, no scripts, no
external URLs, and a Content-Security-Policy that blocks all network loads.
It contains only aggregate figures, never account refs or transaction IDs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from . import __version__
from .engine import Forecast
from .ingest import IngestResult
from .money import format_money
from .schema import RECORD_TYPES

TEMPLATE_DIR = Path(__file__).parent / "templates"
CSS_PATH = Path(__file__).parent / "static" / "app.css"


@dataclass(frozen=True)
class SourceFileSummary:
    name: str
    kind: str
    rows_read: int
    records_accepted: int
    duplicates_ignored: int


def source_summaries(ingest: IngestResult) -> list[SourceFileSummary]:
    return [
        SourceFileSummary(f.file_name, f.file_kind, f.rows_read, f.unique_records, f.duplicates_ignored)
        for f in ingest.files
    ]


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    install_filters(env)
    return env


def install_filters(env: Environment) -> None:
    env.filters["money"] = format_money
    env.filters["pct"] = lambda d: f"{d.normalize():f}%"
    env.filters["isodate"] = lambda d: d.isoformat()
    env.filters["longdate"] = lambda d: f"{d:%B} {d.day}, {d.year}"
    env.filters["titlecase"] = lambda s: s.replace("_", " ").title()
    env.globals["RECORD_TYPES"] = RECORD_TYPES


_env: Environment | None = None


def render_report(forecast: Forecast, ingest: IngestResult, generated_at: datetime) -> str:
    global _env
    if _env is None:
        _env = make_env()
    return _env.get_template("report.html").render(
        fc=forecast,
        a=forecast.assumptions,
        sources=source_summaries(ingest),
        duplicates_ignored=ingest.duplicates_ignored,
        generated_at=generated_at,
        version=__version__,
        css=CSS_PATH.read_text(encoding="utf-8"),
    )


def report_filename(forecast: Forecast) -> str:
    return f"tuition-collections-forecast-{forecast.assumptions.as_of.isoformat()}.html"
