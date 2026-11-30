import datetime as dtm
from typing import Protocol, Sequence

from yoda.mind.memory.data.chroma_summary_record import ChromaSummaryRecord
from yoda.mind.memory.data.conversation import Conversation
from yoda.mind.memory.data.summary_outbox_entry import SummaryOutboxEntry
from yoda.mind.memory.data.summary_search_hit import (
    SummarySearchHit,
    format_archived_summary_block,
    summary_chronological_sort_key,
)


class _ReadableSummaryRecord(Protocol):
    summary_id: str
    document: str
    embedding: list[float]


class SummaryStoreCore:
    @staticmethod
    def flatten_metadata(entry: SummaryOutboxEntry) -> dict[str, str | float]:
        return {
            "compressed_at": entry.compressed_at,
            "content_from_ts": entry.content_from_ts,
            "content_to_ts": entry.content_to_ts,
            "skills": ",".join(entry.skills),
            "topics": ",".join(entry.topics),
        }

    @staticmethod
    def outbox_entries_to_records(
        entries: list[SummaryOutboxEntry],
        embeddings: list[list[float]],
    ) -> list[ChromaSummaryRecord]:
        if len(entries) != len(embeddings):
            raise ValueError(
                f"entries/embeddings length mismatch: {len(entries)} vs {len(embeddings)}"
            )
        return [
            ChromaSummaryRecord(
                summary_id=entry.summary_id,
                document=entry.document,
                embedding=embedding,
                compressed_at=entry.compressed_at,
                content_from_ts=entry.content_from_ts,
                content_to_ts=entry.content_to_ts,
                skills=list(entry.skills),
                topics=list(entry.topics),
            )
            for entry, embedding in zip(entries, embeddings, strict=True)
        ]

    @staticmethod
    def pending_outbox_ids(conversations: list[Conversation]) -> set[str]:
        ids: set[str] = set()
        for conversation in conversations:
            for entry in conversation.pending_vectorization:
                ids.add(entry.summary_id)
        return ids

    @staticmethod
    def is_complete_record(
        record: _ReadableSummaryRecord,
        *,
        expected_dimension: int,
    ) -> bool:
        return bool(record.document) and len(record.embedding) == expected_dimension

    @staticmethod
    def incomplete_ids_to_delete(
        records: list[_ReadableSummaryRecord],
        pending_outbox_ids: set[str],
        *,
        expected_dimension: int,
    ) -> list[str]:
        to_delete: list[str] = []
        for record in records:
            if SummaryStoreCore.is_complete_record(
                record,
                expected_dimension=expected_dimension,
            ):
                continue
            if record.summary_id in pending_outbox_ids:
                continue
            to_delete.append(record.summary_id)
        return to_delete

    @staticmethod
    def parse_period_bounds(
        from_ts: str | None = None,
        to_ts: str | None = None,
    ) -> tuple[dtm.datetime | None, dtm.datetime | None]:
        """Bare YYYY-MM-DD -> 00:00:00+00:00 (from_ts) / 23:59:59.999999+00:00 (to_ts);
        naive ISO-8601 assumes UTC; raises ValueError on malformed input or from_ts > to_ts."""
        start = SummaryStoreCore._parse_bound(from_ts, is_start=True)
        end = SummaryStoreCore._parse_bound(to_ts, is_start=False)
        if start is not None and end is not None and start > end:
            raise ValueError("from_ts is later than to_ts")
        return start, end

    @staticmethod
    def has_active_filters(
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
        topics: list[str] | None = None,
        skills: list[str] | None = None,
    ) -> bool:
        if SummaryStoreCore._nonblank(from_ts) or SummaryStoreCore._nonblank(to_ts):
            return True
        if SummaryStoreCore._nonblank_items(topics):
            return True
        return bool(SummaryStoreCore._nonblank_items(skills))

    @staticmethod
    def filter_and_select_hits(
        candidates: Sequence[SummarySearchHit],
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
        topics: list[str] | None = None,
        skills: list[str] | None = None,
        k: int = 5,
    ) -> list[SummarySearchHit]:
        """AND across active dimensions; OR within topics (case-insensitive substring)
        and skills (case-insensitive exact token); closed-interval overlap on
        [content_from_ts, content_to_ts] (excluding missing/unparseable record bounds
        when a date filter is active); slice filtered[:k] in ANN order, then sort
        chronologically ascending via summary_chronological_sort_key."""
        query_start, query_end = SummaryStoreCore.parse_period_bounds(from_ts, to_ts)
        date_active = query_start is not None or query_end is not None
        topic_needles = SummaryStoreCore._nonblank_items(topics)
        skill_needles = {
            item.casefold() for item in SummaryStoreCore._nonblank_items(skills)
        }
        matched: list[SummarySearchHit] = []
        for hit in candidates:
            if date_active and not SummaryStoreCore._overlaps_period(
                hit,
                query_start,
                query_end,
            ):
                continue
            if topic_needles and not SummaryStoreCore._topics_match(hit, topic_needles):
                continue
            if skill_needles and not SummaryStoreCore._skills_match(hit, skill_needles):
                continue
            matched.append(hit)
        selected = matched[:k] if k > 0 else []
        return sorted(selected, key=SummaryStoreCore._hit_sort_key)

    @staticmethod
    def deduplicate_and_sort_hits(
        hits: Sequence[SummarySearchHit],
    ) -> list[SummarySearchHit]:
        seen: set[str] = set()
        unique: list[SummarySearchHit] = []
        for hit in hits:
            if hit.summary_id in seen:
                continue
            seen.add(hit.summary_id)
            unique.append(hit)
        return sorted(unique, key=SummaryStoreCore._hit_sort_key)

    @staticmethod
    def format_archived_summary(hit: SummarySearchHit) -> str:
        return format_archived_summary_block(
            hit.content_from_ts,
            hit.content_to_ts,
            hit.document,
        )

    @staticmethod
    def format_archived_summaries(hits: Sequence[SummarySearchHit]) -> str:
        """Join formatted blocks with '\\n\\n'."""
        return "\n\n".join(
            SummaryStoreCore.format_archived_summary(hit) for hit in hits
        )

    @staticmethod
    def _nonblank(value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @staticmethod
    def _nonblank_items(values: list[str] | None) -> list[str]:
        if not values:
            return []
        return [item.strip() for item in values if item and item.strip()]

    @staticmethod
    def _parse_bound(value: str | None, *, is_start: bool) -> dtm.datetime | None:
        text = SummaryStoreCore._nonblank(value)
        if text is None:
            return None
        if len(text) == 10 and text[4] == "-" and text[7] == "-":
            try:
                day = dtm.date.fromisoformat(text)
            except ValueError as exc:
                raise ValueError(f"malformed period bound: {value}") from exc
            if is_start:
                return dtm.datetime(day.year, day.month, day.day, tzinfo=dtm.UTC)
            return dtm.datetime(
                day.year,
                day.month,
                day.day,
                23,
                59,
                59,
                999999,
                tzinfo=dtm.UTC,
            )
        parsed = SummaryStoreCore._parse_timestamp(text)
        if parsed is None:
            raise ValueError(f"malformed period bound: {value}")
        return parsed

    @staticmethod
    def _parse_timestamp(value: str) -> dtm.datetime | None:
        normalized = value.strip().replace("Z", "+00:00")
        if " " in normalized and "T" not in normalized:
            normalized = normalized.replace(" ", "T", 1)
        try:
            parsed = dtm.datetime.fromisoformat(normalized)
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dtm.UTC)
        return parsed.astimezone(dtm.UTC)

    @staticmethod
    def _overlaps_period(
        hit: SummarySearchHit,
        query_start: dtm.datetime | None,
        query_end: dtm.datetime | None,
    ) -> bool:
        record_start = SummaryStoreCore._parse_timestamp(hit.content_from_ts)
        record_end = SummaryStoreCore._parse_timestamp(hit.content_to_ts)
        if record_start is None or record_end is None:
            return False
        if query_start is not None and record_end < query_start:
            return False
        if query_end is not None and record_start > query_end:
            return False
        return True

    @staticmethod
    def _topics_match(hit: SummarySearchHit, needles: list[str]) -> bool:
        haystacks = [topic.casefold() for topic in hit.topics]
        return any(
            needle.casefold() in haystack
            for needle in needles
            for haystack in haystacks
        )

    @staticmethod
    def _skills_match(hit: SummarySearchHit, needles: set[str]) -> bool:
        stored = {skill.casefold() for skill in hit.skills}
        return bool(needles & stored)

    @staticmethod
    def _hit_sort_key(hit: SummarySearchHit) -> tuple[int, float, str, float, str]:
        return summary_chronological_sort_key(
            hit.content_from_ts,
            hit.content_to_ts,
            hit.summary_id,
            hit.compressed_at,
        )
