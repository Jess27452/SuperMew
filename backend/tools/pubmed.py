"""PubMed integration with SuperMew's governed, request-owned ToolRegistry."""
from __future__ import annotations

import time

from langchain_core.tools import BaseTool, tool

from backend.runs.request_context import RunRequestContext
from backend.tools.contracts import ToolResultV1, new_tool_failure, new_tool_success
from backend.tools.pubmed_client import PubMedError, search_pubmed_articles


def make_pubmed_search(ctx: RunRequestContext) -> BaseTool:
    @tool("search_pubmed")
    def search_pubmed(query: str, limit: int = 5) -> ToolResultV1:
        """Find public biomedical literature by topic, never by patient identity."""
        started = time.monotonic()
        deadline, cancellation = ctx.provider_runtime()
        try:
            data = search_pubmed_articles(
                query, limit, deadline_at=deadline, cancellation_probe=cancellation
            )
        except PubMedError as exc:
            return new_tool_failure(
                error_code=exc.code,
                retryable=exc.retryable,
                duration_ms=int((time.monotonic() - started) * 1_000),
            )
        return new_tool_success(
            data=data, duration_ms=int((time.monotonic() - started) * 1_000)
        )

    return search_pubmed
