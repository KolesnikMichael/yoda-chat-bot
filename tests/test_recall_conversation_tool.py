import logging

import pytest

from tests.fakes import StubEmbeddingProvider, StubVectorProvider
from yoda.mind.agent.data.agent_data import ToolCall
from yoda.mind.agent.tools.recall_conversation_tool import (
    NO_ARCHIVED_MATCHES_OUTPUT,
    RecallConversationTool,
)
from yoda.mind.memory.data.chroma_summary_record import ChromaSummaryRecord


def _tool(
    embedding: StubEmbeddingProvider | None = None,
    vector: StubVectorProvider | None = None,
) -> tuple[RecallConversationTool, StubEmbeddingProvider, StubVectorProvider]:
    embedding = embedding or StubEmbeddingProvider()
    vector = vector or StubVectorProvider()
    return RecallConversationTool(embedding, vector), embedding, vector


def _call(arguments: dict, chat_id: object = 7) -> ToolCall:
    metadata = {} if chat_id is None else {"chat_id": chat_id}
    return ToolCall(
        tool_name="recall_conversation",
        arguments=arguments,
        metadata=metadata,
    )


def _record(summary_id: str, document: str, embedding: list[float], **kwargs) -> ChromaSummaryRecord:
    return ChromaSummaryRecord(
        summary_id=summary_id,
        document=document,
        embedding=embedding,
        compressed_at=1.0,
        content_from_ts=kwargs.get("content_from_ts", "2024-03-01T00:00:00+00:00"),
        content_to_ts=kwargs.get("content_to_ts", "2024-03-04T00:00:00+00:00"),
        skills=kwargs.get("skills", ["search_web"]),
        topics=kwargs.get("topics", ["garden"]),
    )


def test_recall_schema_excludes_identity_and_storage_fields():
    schema = RecallConversationTool.parameters_schema.model_json_schema()
    properties = set(schema["properties"])
    assert properties == {"query", "from_ts", "to_ts", "topics", "skills", "k"}
    assert schema["required"] == ["query"]
    assert RecallConversationTool.terminal is False
    tool, _, _ = _tool()
    assert "memory_provider" not in tool.__dict__


@pytest.mark.asyncio
async def test_recall_validation_failures_do_not_embed():
    tool, embedding, _vector = _tool()
    cases = [
        _call({"query": "garden"}, chat_id=None),
        _call({"query": "garden"}, chat_id=True),
        _call({"query": "   "}),
        _call({"query": "garden", "k": 0}),
        _call({"query": "garden", "k": 21}),
        _call({"query": "garden", "participants": ["a"]}),
        _call({"query": "garden", "from_ts": "nope"}),
        _call({"query": "garden", "from_ts": "2024-05-01", "to_ts": "2024-01-01"}),
    ]
    for call in cases:
        result = await tool.execute(call)
        assert result.success is False
        assert result.recall_facts is None
    assert embedding.calls == []


@pytest.mark.asyncio
async def test_recall_success_attaches_formatted_facts_and_debug_log(caplog):
    embedding = StubEmbeddingProvider(dimension=3)
    vector = StubVectorProvider()
    await vector.persist_summaries(
        7,
        [
            _record("late", "Late garden", [0.0, 0.0, 1.0], content_from_ts="2024-06-01T00:00:00+00:00", content_to_ts="2024-06-02T00:00:00+00:00"),
            _record("early", "Early garden", [1.0, 0.0, 0.0], content_from_ts="2024-01-01T00:00:00+00:00", content_to_ts="2024-01-02T00:00:00+00:00"),
            _record("other", "Weather", [1.0, 0.0, 0.0], topics=["weather"], skills=["schedule_message"]),
        ],
    )
    tool, _, _ = _tool(embedding, vector)
    with caplog.at_level(logging.DEBUG):
        result = await tool.execute(_call({
            "query": "garden plans",
            "topics": ["GARDEN"],
            "from_ts": "2024-01-01",
            "k": 5,
        }))
    assert result.success is True
    assert result.recall_facts is not None
    assert [item.summary_id for item in result.recall_facts.matches] == ["early", "late"]
    assert result.output.startswith("[Archived summary · 2024-01-01 — 2024-01-02]")
    assert "Early garden" in result.output
    assert "Late garden" in result.output
    assert "Weather" not in result.output
    assert vector.search_calls[0][3] is True
    assert any(record.levelno == logging.DEBUG and "garden plans" in record.message for record in caplog.records)
    assert not any(record.levelno >= logging.INFO and "garden plans" in record.message for record in caplog.records)


@pytest.mark.asyncio
async def test_recall_zero_matches_is_successful_empty_evidence():
    tool, embedding, vector = _tool(StubEmbeddingProvider(dimension=3), StubVectorProvider())
    result = await tool.execute(_call({"query": "garden"}))
    assert result.success is True
    assert result.output == NO_ARCHIVED_MATCHES_OUTPUT
    assert result.recall_facts is not None
    assert result.recall_facts.matches == ()
    assert embedding.calls == [["garden"]]
    assert vector.search_calls[0][3] is False


@pytest.mark.asyncio
async def test_recall_provider_errors_return_failure_without_facts():
    embed_fail, _, _ = _tool(StubEmbeddingProvider(fail=True), StubVectorProvider())
    failed_embed = await embed_fail.execute(_call({"query": "garden"}))
    assert failed_embed.success is False
    assert failed_embed.recall_facts is None

    vector = StubVectorProvider(search_error=RuntimeError("search down"))
    search_fail, _, _ = _tool(StubEmbeddingProvider(dimension=3), vector)
    failed_search = await search_fail.execute(_call({"query": "garden"}))
    assert failed_search.success is False
    assert failed_search.recall_facts is None
    assert "search down" in failed_search.output
