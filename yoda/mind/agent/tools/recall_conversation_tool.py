import logging

from pydantic import BaseModel, ConfigDict, Field

from yoda.mind.agent.data.agent_data import ToolCall, ToolResult
from yoda.mind.agent.data.outcome_data import RecallResultFacts, RecalledSummaryItem
from yoda.mind.agent.tools.tool_port import Tool
from yoda.mind.memory.embedding import EmbeddingProvider
from yoda.mind.memory.summary_store_core import SummaryStoreCore
from yoda.mind.memory.vector import VectorProvider

logger = logging.getLogger(__name__)

NO_ARCHIVED_MATCHES_OUTPUT = (
    "No archived conversation summaries matched the query. "
    "If you applied topic, skill, or narrow date filters, relax or omit them and retry once; "
    "otherwise finish."
)


class RecallConversationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str
    from_ts: str | None = None
    to_ts: str | None = None
    topics: list[str] | None = None
    skills: list[str] | None = None
    k: int = Field(default=5, ge=1, le=20)


class RecallConversationTool(Tool):
    name = "recall_conversation"
    parameters_schema = RecallConversationParams
    terminal = False

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_provider: VectorProvider,
    ) -> None:
        self._embedding_provider = embedding_provider
        self._vector_provider = vector_provider

    async def execute(self, call: ToolCall) -> ToolResult:
        chat_id = call.metadata.get("chat_id")
        if not isinstance(chat_id, int) or isinstance(chat_id, bool):
            return self._failure("Missing or invalid chat_id")
        try:
            params = RecallConversationParams.model_validate(call.arguments)
        except Exception as exc:
            return self._failure(f"Invalid parameters: {exc}")
        query = params.query.strip()
        if not query:
            return self._failure("query must be non-blank")
        try:
            SummaryStoreCore.parse_period_bounds(params.from_ts, params.to_ts)
        except ValueError as exc:
            return self._failure(str(exc))

        fetch_all = SummaryStoreCore.has_active_filters(
            from_ts=params.from_ts,
            to_ts=params.to_ts,
            topics=params.topics,
            skills=params.skills,
        )
        try:
            embedding = await self._embedding_provider.embed(query)
            candidates = await self._vector_provider.search(
                chat_id,
                embedding,
                params.k,
                fetch_all=fetch_all,
            )
        except Exception as exc:
            logger.debug("recall provider error: %s", exc)
            return self._failure(f"Recall failed: {exc}")

        selected = SummaryStoreCore.filter_and_select_hits(
            candidates,
            from_ts=params.from_ts,
            to_ts=params.to_ts,
            topics=params.topics,
            skills=params.skills,
            k=params.k,
        )
        logger.debug(
            "recall query=%s match_count=%s ids=%s",
            query,
            len(selected),
            [hit.summary_id for hit in selected],
        )
        matches = tuple(
            RecalledSummaryItem(
                summary_id=hit.summary_id,
                content_from_ts=hit.content_from_ts,
                content_to_ts=hit.content_to_ts,
                rendered_block=SummaryStoreCore.format_archived_summary(hit),
            )
            for hit in selected
        )
        if matches:
            output = SummaryStoreCore.format_archived_summaries(selected)
        else:
            output = NO_ARCHIVED_MATCHES_OUTPUT
        return ToolResult(
            tool_name=self.name,
            output=output,
            success=True,
            recall_facts=RecallResultFacts(matches=matches),
        )

    def _failure(self, output: str) -> ToolResult:
        return ToolResult(tool_name=self.name, output=output, success=False)
