import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from forecast_tool.calendars import PRESETS  # noqa: E402
from forecast_tool.engine import Assumptions  # noqa: E402
from forecast_tool.ingest import Record  # noqa: E402

EXAMPLES = ROOT / "forecast_tool" / "static" / "examples"
AS_OF = date(2026, 10, 15)
CAL = PRESETS["ay2026-27"]

_counter = [0]


def rec(account, record_type, category, when, amount, status=None, source="SIS", txn=None):
    if status is None:
        status = "SCHEDULED" if record_type == "EXPECTED_PAYMENT" else "POSTED"
    if txn is None:
        _counter[0] += 1
        txn = f"T{_counter[0]:06d}"
    return Record(source, txn, account, record_type, category, date.fromisoformat(when), Decimal(amount), status)


def assumptions(rate="100", delay=0, as_of=AS_OF, calendar=CAL):
    return Assumptions(as_of=as_of, collection_rate_pct=Decimal(rate), payment_delay_days=delay, calendar=calendar)


@pytest.fixture
def example_uploads():
    return [(p.name, p.read_bytes()) for p in sorted(EXAMPLES.iterdir())]
