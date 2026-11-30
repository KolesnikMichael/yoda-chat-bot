import dataclasses

import pytest

from yoda.mind.memory.data.chroma_summary_record import ChromaSummaryRecord
from yoda.mind.memory.data.conversation import Conversation
from yoda.mind.memory.data.summary_outbox_entry import SummaryOutboxEntry
from yoda.mind.memory.data.summary_store_settings import SummaryStoreSettings
from yoda.mind.memory.summary_store_core import SummaryStoreCore
from yoda.mind.memory.vector import StoredSummaryRecord


def test_summary_store_settings_from_dict_valid():
    settings = SummaryStoreSettings.from_dict(
        {
            "persist_directory": "data/chroma",
            "collection_prefix": "chat_",
            "embeddings": {
                "model_name": "openai/text-embedding-3-small",
                "openrouter_api_key": "sk-test",
            },
            "search": {"ignored": True},
            "document_encryption": {"ignored": True},
        }
    )
    assert settings.persist_directory == "data/chroma"
    assert settings.collection_prefix == "chat_"
    assert not hasattr(settings, "embeddings")


def test_summary_store_settings_without_embeddings_block():
    settings = SummaryStoreSettings.from_dict(
        {
            "persist_directory": "data/chroma",
            "collection_prefix": "chat_",
        }
    )
    assert settings.persist_directory == "data/chroma"
    assert settings.collection_prefix == "chat_"


def test_chroma_summary_record_is_immutable():
    record = ChromaSummaryRecord(
        summary_id="abc",
        document="summary text",
        embedding=[0.1, 0.2],
        compressed_at=1.0,
        content_from_ts="2026-01-01T00:00:00+00:00",
        content_to_ts="2026-01-01T01:00:00+00:00",
        skills=["skill-a"],
        topics=["topic-b"],
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.document = "mutated"  # type: ignore[misc]


def test_summary_store_core_flatten_metadata():
    entry = SummaryOutboxEntry(
        summary_id="id-1",
        document="doc",
        compressed_at=42.0,
        content_from_ts="from",
        content_to_ts="to",
        skills=["a", "b"],
        topics=["x"],
        added_at="2026-01-01T00:00:00+00:00",
    )
    metadata = SummaryStoreCore.flatten_metadata(entry)
    assert metadata == {
        "compressed_at": 42.0,
        "content_from_ts": "from",
        "content_to_ts": "to",
        "skills": "a,b",
        "topics": "x",
    }


def test_summary_store_core_outbox_entries_to_records():
    entry = SummaryOutboxEntry(
        summary_id="id-1",
        document="doc",
        compressed_at=1.0,
        content_from_ts="from",
        content_to_ts="to",
        skills=["s"],
        topics=["t"],
        added_at="2026-01-01T00:00:00+00:00",
    )
    records = SummaryStoreCore.outbox_entries_to_records([entry], [[0.1, 0.2]])
    assert len(records) == 1
    assert records[0].summary_id == "id-1"
    assert records[0].embedding == [0.1, 0.2]


def test_summary_store_core_pending_outbox_ids():
    entry = SummaryOutboxEntry(
        summary_id="id-1",
        document="doc",
        compressed_at=1.0,
        content_from_ts="from",
        content_to_ts="to",
        skills=[],
        topics=[],
        added_at="2026-01-01T00:00:00+00:00",
    )
    conversation = Conversation(chat_id=1, pending_vectorization=[entry])
    assert SummaryStoreCore.pending_outbox_ids([conversation]) == {"id-1"}


def test_summary_store_core_is_complete_record():
    complete = StoredSummaryRecord(summary_id="a", document="text", embedding=[0.0] * 3)
    incomplete_doc = StoredSummaryRecord(summary_id="b", document="", embedding=[0.0] * 3)
    incomplete_dim = StoredSummaryRecord(summary_id="c", document="text", embedding=[0.0])
    assert SummaryStoreCore.is_complete_record(complete, expected_dimension=3)
    assert not SummaryStoreCore.is_complete_record(incomplete_doc, expected_dimension=3)
    assert not SummaryStoreCore.is_complete_record(incomplete_dim, expected_dimension=3)


def test_format_summary_date_label_normalizes_iso_and_empty():
    from yoda.mind.memory.data.summary_search_hit import format_summary_date_label

    assert format_summary_date_label("") == "?"
    assert format_summary_date_label("2024-03-02T15:04:05+00:00") == "2024-03-02"
    assert format_summary_date_label("2024-03-02T15:04:05Z") == "2024-03-02"
    assert format_summary_date_label("2024-03-02 15:04:05+00:00") == "2024-03-02"


def test_summary_chronological_sort_key_orders_parsed_before_unparseable():
    from yoda.mind.memory.data.summary_search_hit import summary_chronological_sort_key

    earlier = summary_chronological_sort_key(
        "2024-01-01T00:00:00+00:00",
        "2024-01-02T00:00:00+00:00",
        "b",
        2.0,
    )
    later = summary_chronological_sort_key(
        "2024-06-01T00:00:00Z",
        "2024-06-02T00:00:00Z",
        "a",
    )
    missing = summary_chronological_sort_key("", "2024-01-01T00:00:00+00:00", "z")
    broken = summary_chronological_sort_key("not-a-date", "", "y", 1.0)
    assert earlier < later < missing
    assert earlier < broken
    assert missing[0] == 1
    assert broken[0] == 1
    same_start_a = summary_chronological_sort_key(
        "2024-01-01T00:00:00+00:00",
        "2024-01-02T00:00:00+00:00",
        "a",
        1.0,
    )
    same_start_b = summary_chronological_sort_key(
        "2024-01-01T00:00:00+00:00",
        "2024-01-02T00:00:00+00:00",
        "b",
        1.0,
    )
    assert same_start_a < same_start_b


def test_format_archived_summary_block_uses_archived_header():
    from yoda.mind.memory.data.summary_search_hit import format_archived_summary_block

    rendered = format_archived_summary_block(
        "2024-03-01T00:00:00+00:00",
        "2024-03-04T00:00:00+00:00",
        "Talked about the garden.",
    )
    assert rendered == (
        "[Archived summary · 2024-03-01 — 2024-03-04]\n"
        "Talked about the garden."
    )
    assert rendered.startswith("[Archived summary · ")
    assert "[Summary · " not in rendered


def test_summary_search_hit_is_immutable():
    from yoda.mind.memory.data.summary_search_hit import SummarySearchHit

    hit = SummarySearchHit(
        summary_id="sum-1",
        document="narrative",
        compressed_at=1.5,
        content_from_ts="2024-01-01T00:00:00+00:00",
        content_to_ts="2024-01-02T00:00:00+00:00",
        skills=["search_web"],
        topics=["garden"],
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        hit.document = "other"  # type: ignore[misc]


def _hit(
    summary_id: str,
    *,
    document: str = "narrative",
    content_from_ts: str = "2024-03-01T00:00:00+00:00",
    content_to_ts: str = "2024-03-02T00:00:00+00:00",
    skills: list[str] | None = None,
    topics: list[str] | None = None,
    compressed_at: float = 1.0,
):
    from yoda.mind.memory.data.summary_search_hit import SummarySearchHit

    return SummarySearchHit(
        summary_id=summary_id,
        document=document,
        compressed_at=compressed_at,
        content_from_ts=content_from_ts,
        content_to_ts=content_to_ts,
        skills=skills or [],
        topics=topics or [],
    )


def test_parse_period_bounds_normalizes_dates_and_rejects_bad_ranges():
    import datetime as dtm

    start, end = SummaryStoreCore.parse_period_bounds("2024-03-01", "2024-03-02")
    assert start == dtm.datetime(2024, 3, 1, 0, 0, 0, tzinfo=dtm.UTC)
    assert end == dtm.datetime(2024, 3, 2, 23, 59, 59, 999999, tzinfo=dtm.UTC)

    naive, zulu = SummaryStoreCore.parse_period_bounds(
        "2024-03-01T12:30:00",
        "2024-03-01T18:00:00Z",
    )
    assert naive == dtm.datetime(2024, 3, 1, 12, 30, tzinfo=dtm.UTC)
    assert zulu == dtm.datetime(2024, 3, 1, 18, 0, tzinfo=dtm.UTC)

    spaced, absent = SummaryStoreCore.parse_period_bounds(
        "2024-03-01 08:00:00+00:00",
        None,
    )
    assert spaced == dtm.datetime(2024, 3, 1, 8, 0, tzinfo=dtm.UTC)
    assert absent is None
    assert SummaryStoreCore.parse_period_bounds(None, None) == (None, None)

    with pytest.raises(ValueError):
        SummaryStoreCore.parse_period_bounds("not-a-date", None)
    with pytest.raises(ValueError):
        SummaryStoreCore.parse_period_bounds("2024-03-02", "2024-03-01")


def test_filter_and_select_has_active_filters_ignores_blank_dimensions():
    assert SummaryStoreCore.has_active_filters() is False
    assert SummaryStoreCore.has_active_filters(from_ts="  ", topics=[" "], skills=[]) is False
    assert SummaryStoreCore.has_active_filters(topics=["garden"]) is True
    assert SummaryStoreCore.has_active_filters(skills=["search_web"]) is True
    assert SummaryStoreCore.has_active_filters(to_ts="2024-03-01") is True


def test_filter_and_select_hits_and_or_topk_then_chronological():
    early = _hit(
        "early",
        document="early garden",
        content_from_ts="2024-01-01T00:00:00+00:00",
        content_to_ts="2024-01-10T00:00:00+00:00",
        topics=["Garden plans"],
        skills=["search_web"],
    )
    middle = _hit(
        "middle",
        document="middle weather",
        content_from_ts="2024-02-01T00:00:00+00:00",
        content_to_ts="2024-02-10T00:00:00+00:00",
        topics=["weather"],
        skills=["schedule_message"],
    )
    late = _hit(
        "late",
        document="late garden",
        content_from_ts="2024-04-01T00:00:00+00:00",
        content_to_ts="2024-04-10T00:00:00+00:00",
        topics=["garden"],
        skills=["Search_Web"],
    )
    undated = _hit(
        "undated",
        content_from_ts="",
        content_to_ts="",
        topics=["garden"],
        skills=["search_web"],
    )
    # ANN order: late, undated, early, middle
    candidates = [late, undated, early, middle]

    selected = SummaryStoreCore.filter_and_select_hits(
        candidates,
        from_ts="2024-01-05",
        to_ts="2024-03-01",
        topics=["GARDEN", "weather"],
        skills=["search_web"],
        k=5,
    )
    # early overlaps Jan 5 (ends Jan 10) and matches garden + search_web.
    # late is April, outside the window. middle skill mismatches. undated excluded.
    assert [hit.summary_id for hit in selected] == ["early"]

    top = SummaryStoreCore.filter_and_select_hits(
        [late, early, middle],
        topics=["garden", "weather"],
        k=2,
    )
    # ANN top 2 among matches are late then early; chronological sort flips them.
    assert [hit.summary_id for hit in top] == ["early", "late"]


def test_filter_and_select_hits_closed_vocabulary_skills_case_insensitive():
    hit = _hit("lookup", skills=["retrieve_information"])
    matched = SummaryStoreCore.filter_and_select_hits(
        [hit],
        skills=["Retrieve_Information"],
        k=5,
    )
    assert [item.summary_id for item in matched] == ["lookup"]

    missed = SummaryStoreCore.filter_and_select_hits(
        [hit],
        skills=["schedule_work"],
        k=5,
    )
    assert missed == []


def test_deduplicate_archived_hits_keeps_first_and_sorts():
    first = _hit("same", document="first", content_from_ts="2024-05-01T00:00:00+00:00")
    duplicate = _hit("same", document="second", content_from_ts="2024-01-01T00:00:00+00:00")
    other = _hit("other", document="other", content_from_ts="2024-02-01T00:00:00+00:00")
    merged = SummaryStoreCore.deduplicate_and_sort_hits([first, other, duplicate])
    assert [hit.summary_id for hit in merged] == ["other", "same"]
    assert merged[1].document == "first"


def test_format_archived_summaries_joins_blocks():
    hits = [
        _hit("a", document="Alpha", content_from_ts="2024-01-01T00:00:00+00:00", content_to_ts="2024-01-02T00:00:00+00:00"),
        _hit("b", document="Beta", content_from_ts="2024-02-01T00:00:00+00:00", content_to_ts="2024-02-03T00:00:00+00:00"),
    ]
    rendered = SummaryStoreCore.format_archived_summaries(hits)
    assert rendered == (
        "[Archived summary · 2024-01-01 — 2024-01-02]\nAlpha\n\n"
        "[Archived summary · 2024-02-01 — 2024-02-03]\nBeta"
    )
    assert SummaryStoreCore.format_archived_summary(hits[0]) in rendered
    assert SummaryStoreCore.format_archived_summaries([]) == ""


def test_summary_store_core_incomplete_ids_to_delete():
    complete = StoredSummaryRecord(summary_id="keep-complete", document="x", embedding=[0.0] * 2)
    orphan = StoredSummaryRecord(summary_id="delete-me", document="", embedding=[])
    retryable = StoredSummaryRecord(summary_id="retry", document="", embedding=[])
    pending = {"retry"}
    to_delete = SummaryStoreCore.incomplete_ids_to_delete(
        [complete, orphan, retryable],
        pending,
        expected_dimension=2,
    )
    assert to_delete == ["delete-me"]
