import datetime as dtm
import math
from dataclasses import dataclass


def _normalize_iso(iso_ts: str) -> str:
    normalized = iso_ts.strip().replace("Z", "+00:00")
    if " " in normalized and "T" not in normalized:
        normalized = normalized.replace(" ", "T", 1)
    return normalized


def _parse_utc_datetime(iso_ts: str) -> dtm.datetime | None:
    if not iso_ts or not iso_ts.strip():
        return None
    try:
        parsed = dtm.datetime.fromisoformat(_normalize_iso(iso_ts))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dtm.UTC)
    return parsed.astimezone(dtm.UTC)


def format_summary_date_label(iso_ts: str) -> str:
    """Normalize ISO-8601 ('Z' / space separator) to 'YYYY-MM-DD', or '?' when empty."""
    if not iso_ts:
        return "?"
    parsed = _parse_utc_datetime(iso_ts)
    if parsed is None:
        return iso_ts[:10] if len(iso_ts) >= 10 else iso_ts
    return parsed.strftime("%Y-%m-%d")


def summary_chronological_sort_key(
    content_from_ts: str,
    content_to_ts: str,
    summary_id: str,
    compressed_at: float = 0.0,
) -> tuple[int, float, str, float, str]:
    """(0, utc_epoch, content_to_ts, compressed_at, summary_id) when content_from_ts parses;
    (1, inf, content_from_ts, compressed_at, summary_id) when empty/unparseable."""
    parsed = _parse_utc_datetime(content_from_ts)
    if parsed is None:
        return (1, math.inf, content_from_ts, compressed_at, summary_id)
    return (0, parsed.timestamp(), content_to_ts, compressed_at, summary_id)


def format_archived_summary_block(
    content_from_ts: str,
    content_to_ts: str,
    document: str,
) -> str:
    """Return '[Archived summary · YYYY-MM-DD — YYYY-MM-DD]\\n<document>'."""
    from_label = format_summary_date_label(content_from_ts)
    to_label = format_summary_date_label(content_to_ts)
    return f"[Archived summary · {from_label} — {to_label}]\n{document}"


@dataclass(frozen=True)
class SummarySearchHit:
    summary_id: str
    document: str
    compressed_at: float
    content_from_ts: str
    content_to_ts: str
    skills: list[str]
    topics: list[str]
