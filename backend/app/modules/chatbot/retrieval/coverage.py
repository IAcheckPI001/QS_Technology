"""Load technical document coverage before building the serving stages."""
import logging

from app.modules.chatbot.extraction.registry import extend_technical_coverage
from app.modules.chatbot.repositories.doc_chunk_v2_repository import DocChunkV2Repository


async def load_technical_coverage(
    repository: DocChunkV2Repository, *, logger: logging.Logger = logging.getLogger(__name__),
) -> list[str]:
    """Use the same visibility policy as retrieval, keeping the static registry on DB failure."""
    try:
        added = extend_technical_coverage(await repository.technical_docs_models())
    except Exception:
        logger.warning("Không nạp được coverage technical_docs từ doc_chunks_v2; dùng registry tĩnh", exc_info=True)
        return []
    logger.info(
        "Coverage technical_docs từ doc_chunks_v2 (approved_only=%s): thêm %s",
        repository.options.approved_only, ", ".join(added) or "không model nào",
    )
    return added
