import logging
from typing import Any

from langchain_core.callbacks import CallbackManagerForToolRun
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import BaseTool
from pydantic import Field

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


class SearchPoliciesTool(BaseTool):
    """用自然语言查询政策向量库。"""

    name: str = "search_policies"
    description: str = (
        "按自然语言问题检索已入库的政策。"
        "返回相关原文片段及其标题、发布页链接和原文位置。"
    )
    retriever: BaseRetriever = Field(exclude=True, repr=False)

    def _run(
        self, query: str, run_manager: CallbackManagerForToolRun | None = None
    ) -> dict[str, Any]:
        query = query.strip()
        if not query:
            return {"status": "invalid_query", "message": "请提供检索问题。", "matches": []}

        config = {"callbacks": run_manager.get_child()} if run_manager else None
        try:
            documents = self.retriever.invoke(query, config=config)
        except Exception:
            logger.warning("检索政策向量库失败。", exc_info=True)
            return {"status": "search_error", "message": "政策向量库暂时无法检索。", "matches": []}

        return {
            "status": "ok" if documents else "not_found",
            "matches": [
                {"text": document.page_content, "metadata": document.metadata}
                for document in documents
            ],
        }
