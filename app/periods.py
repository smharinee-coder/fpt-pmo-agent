"""Reporting calendar for the fixed 2026 simulation."""
import calendar
from datetime import date
import re

from pydantic import BaseModel, ConfigDict, model_validator

DEFAULT = "2026-11"
ASSESSMENT = date(2026, 12, 17)
CLOSE = date(2026, 11, 30)
IDS = [f"2026-{m:02d}" for m in range(1, 12)] + [f"2026-Q{i}" for i in range(1, 5)] + ["2026-FY"]


class ReportingPeriod(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    label: str
    start: date
    end: date
    cutoff: date
    closed: bool
    coverage: str

    @model_validator(mode="after")
    def validate_calendar(self):
        if self.model_dump() != attributes(self.id):
            raise ValueError("Period and financial coverage do not match")
        return self

    @property
    def months(self):
        return [f"2026-{m:02d}" for m in range(self.start.month, self.cutoff.month + 1)]


def attributes(key):
    if key not in IDS:
        raise ValueError("Select one listed 2026 period. December is not closed.")
    suffix = key[5:]
    if suffix == "FY":
        first, last, label = 1, 12, "2026 year-to-date"
    elif suffix.startswith("Q"):
        last = 3 * int(suffix[1])
        first, label = last - 2, f"{suffix} 2026"
        if last == 12:
            label += " quarter-to-date"
    else:
        first = last = int(suffix)
        label = f"{calendar.month_name[first]} 2026"
    end = date(2026, last, calendar.monthrange(2026, last)[1])
    if end > CLOSE:
        label += f" through {CLOSE}"
    return dict(id=key, label=label, start=date(2026, first, 1), end=end,
                cutoff=min(end, CLOSE), closed=end <= CLOSE,
                coverage="complete_period" if end <= CLOSE else "period_to_date")


def select(key):
    return ReportingPeriod(**attributes(key))


def from_text(text, active=None):
    """Resolve one supported period. A selected 2026 context supplies the year."""
    text = text.casefold()
    years = re.findall(r"\b(?:19|20)\d\d\b", text)
    if (years and years != ["2026"]) or (not years and not active):
        raise ValueError("Choose one year")
    tokens = re.findall(r"\bq\d+\b|\b(?:fy|full[- ]year|annual|year[- ]to[- ]date|ytd)\b", text)
    candidates = ["2026-" + (t.upper() if t.startswith("q") else "FY") for t in tokens]
    candidates += re.findall(r"\b2026-\d+\b", text)
    for i in range(1, 13):
        if re.search(rf"\b({calendar.month_name[i].lower()}|{calendar.month_abbr[i].lower()})\b", text):
            candidates.append(f"2026-{i:02d}")
    if re.search(r"\b(last|next|previous|first|second|third|fourth) (month|quarter|year)\b|\b20\d\d[-/]\d+[-/]", text):
        raise ValueError("Unsupported date")
    if re.search(r"\b(latest|qtd|quarter[- ]to[- ]date)\b", text):
        if "latest" in text:
            candidates.append(DEFAULT)
        elif not candidates:
            candidates.append("2026-Q4")
        elif candidates != ["2026-Q4"]:
            raise ValueError("Only Q4 is quarter-to-date")
    if not candidates and active and not years and not re.search(r"\b(quarter|month|year)\b", text):
        return select(active)
    if len(candidates) != 1:
        raise ValueError("Choose one reporting period")
    return select(candidates[0])


def database_period(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='reporting_context'").fetchone():
        return db.execute("SELECT period FROM reporting_context").fetchone()[0]
    return DEFAULT
