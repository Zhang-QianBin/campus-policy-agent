import logging
from typing import Any

from langchain_core.tools import BaseTool

from scripts.document_storage import read_document
from scripts.paths import SAMPLES_DIR
from scripts.sources import load_sources


logger = logging.getLogger(__name__)


class ReadPolicyTool(BaseTool):
    """按登记编号读取政策正文。"""

    name: str = "read_policy"
    description: str = (
        "根据已知的政策来源编号（例如 policy-002）读取正文，"
        "返回原文记录、位置、读取状态和发布页链接。"
    )

    def _run(self, source_id: str) -> dict[str, Any]:
        try:
            sources = load_sources()
            source = next(
                (entry for entry in sources["sources"] if entry["source_id"] == source_id),
                None,
            )
            if source is None:
                return {
                    "status": "not_found",
                    "source_id": source_id,
                    "message": "来源清单中没有这个政策编号。",
                }

            body_entries = [
                entry for entry in source["files"] if entry["role"] == "body" and entry["parse"]
            ]
            if len(body_entries) != 1:
                return {
                    "status": "read_error",
                    "source_id": source_id,
                    "message": "这个政策编号没有唯一的可解析正文。",
                }

            path = SAMPLES_DIR / source["source_id"] / body_entries[0]["path"]
            document = read_document(path, sources=sources)
            return {**document, "page_url": source["page_url"]}
        except Exception:
            logger.warning("读取政策正文失败：%s", source_id, exc_info=True)
            return {
                "status": "read_error",
                "source_id": source_id,
                "message": "读取政策正文或来源清单时发生错误。",
            }
