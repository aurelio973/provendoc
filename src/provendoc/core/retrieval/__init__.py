"""LLM-as-retriever protocol package.

BlockRequestSession: a transport-agnostic two-round protocol where
the model itself picks the blocks it needs from a synthesized
content index — vector-free retrieval over pipeline output.
"""

from provendoc.core.retrieval.block_request import BlockRequestSession

__all__ = ["BlockRequestSession"]
