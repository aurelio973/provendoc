"""SDK entry for the LLM-as-retriever block-request protocol.

Two-round, vector-free retrieval over a parsed document (verified
end to end in a 2026-12 internal A/B campaign: 4/4 on an
oversized-document question set where full-file upload scored
0/4, at 29% of the full context):

    from provendoc import Provendoc
    from provendoc.sdk.retrieval import indexed_retrieval

    client = Provendoc()
    result = client.auto_pipeline("paper.pdf")

    session = indexed_retrieval(result, "论文的作者是谁？")
    chat.send(session.request_message())          # round 1: index
    session.select(chat.last_reply())             # parse "[1-8]"
    chat.send(session.delivery_message())         # round 2: blocks

The session owns no transport: whatever chat channel you use, you
drive the two rounds yourself (see core/retrieval/block_request.py
for the protocol contract and honesty rules).
"""

from __future__ import annotations

from typing import List

from provendoc.core.retrieval import BlockRequestSession
from provendoc.sdk.export import _extract_units


def indexed_retrieval(
    data,
    question: str,
    *,
    preview_chars: int = 40,
) -> BlockRequestSession:
    """Build a two-round block-request session over ``data``.

    Args:
        data: IngestionResult, RepresentationResult, or
              List[RepresentationUnit] (same input as export_markdown)
        question: the question(s) to answer (any text; multi-question
                  prompts work — the model lists ids per question).
        preview_chars: preview budget for headingless index lines.

    Returns:
        A BlockRequestSession; call request_message() ->
        select(reply) -> delivery_message().
    """
    units: List = _extract_units(data)
    return BlockRequestSession(
        units, question, preview_chars=preview_chars
    )
