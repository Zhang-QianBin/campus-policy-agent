import argparse
import json
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever
from langchain_text_splitters import RecursiveCharacterTextSplitter

from scripts.document_storage import read_document
from scripts.paths import SAMPLES_DIR
from scripts.sources import load_sources


PILOT_PATHS = (
    "policy-001/body.md",
    "policy-002/body.md",
    "policy-003/body.md",
    "policy-004/body.md",
    "policy-005/body.md",
    "policy-001/attachments/unpacked/2024级本科专业培养方案/03电子信息学院2024级本科专业培养方案.pdf",
)
DEFAULT_INDEX_DIR = SAMPLES_DIR.parent / "processed" / "policy-vector-pilot"
COLLECTION_NAME = "campus-policy-pilot"
READY_FILE = "index-ready"
MODEL_NAME = "BAAI/bge-small-zh-v1.5"
MODEL_REVISION = "7999e1d3359715c523056ef9478215996d62a620"


class PolicyDocumentLoader(BaseLoader):
    """将已登记样本的可引用文字转换成 LangChain 文档。"""

    def __init__(self, paths: Sequence[str] = PILOT_PATHS):
        self.paths = paths

    def lazy_load(self) -> Iterator[Document]:
        sources = load_sources()
        sources_by_id = {entry["source_id"]: entry for entry in sources["sources"]}
        for relative_path in self.paths:
            result = read_document(SAMPLES_DIR / relative_path, sources=sources)
            info = result["metadata"]
            source = sources_by_id[info["source_id"]]

            for record_number, record in enumerate(result["records"], start=1):
                if not record["text"].strip():
                    continue
                location = {
                    key: value for key, value in record["location"].items()
                    if value is not None
                }
                yield Document(
                    page_content=record["text"],
                    metadata={
                        "source_id": info["source_id"],
                        "title": info["title"],
                        "page_url": source["page_url"],
                        "file_path": info["file_path"],
                        "record_type": record["type"],
                        "record_number": record_number,
                        **location,
                    },
                )


def split_policy_documents(documents: Sequence[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=400,
        chunk_overlap=50,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        keep_separator="end",
        add_start_index=True,
    )
    return splitter.split_documents(documents)


def build_policy_index(index_dir: Path, embeddings: Embeddings) -> dict[str, int]:
    """为试点语料建立一份向量索引快照。"""
    documents = PolicyDocumentLoader().load()
    chunks = split_policy_documents(documents)
    if not chunks:
        raise ValueError("样本文档没有可索引的文字。")

    index_dir.mkdir(parents=True, exist_ok=False)
    store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(index_dir),
    )
    store.add_documents(chunks)
    (index_dir / READY_FILE).touch()
    return {
        "files": len({document.metadata["file_path"] for document in documents}),
        "chunks": len(chunks),
    }


def open_policy_index(index_dir: Path, embeddings: Embeddings) -> Chroma:
    if not (index_dir / READY_FILE).is_file():
        raise FileNotFoundError(f"找不到已建成的索引：{index_dir}")
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(index_dir),
        create_collection_if_not_exists=False,
    )


def open_policy_retriever(index_dir: Path, embeddings: Embeddings) -> BaseRetriever:
    store = open_policy_index(index_dir, embeddings)
    return store.as_retriever(search_kwargs={"k": 3})


def local_embeddings() -> Embeddings:
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=MODEL_NAME,
        model_kwargs={"device": "cpu", "revision": MODEL_REVISION},
        encode_kwargs={"normalize_embeddings": True},
        query_encode_kwargs={
            "normalize_embeddings": True,
            "prompt": "为这个句子生成表示以用于检索相关文章：",
        },
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="建立或查询试点政策向量索引。")
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR, help="Chroma 索引目录")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="从 6 份登记文档建立索引")
    search = commands.add_parser("search", help="查询已有索引")
    search.add_argument("query", help="自然语言问题")
    args = parser.parse_args(argv)
    if args.command == "search" and not args.query.strip():
        parser.error("请输入查询问题。")

    try:
        embeddings = local_embeddings()
        if args.command == "build":
            output = build_policy_index(args.index_dir, embeddings)
        else:
            retriever = open_policy_retriever(args.index_dir, embeddings)
            output = [
                {"text": document.page_content, "metadata": document.metadata}
                for document in retriever.invoke(args.query)
            ]
    except (ImportError, OSError, ValueError) as error:
        print(f"向量索引操作失败：{error}", file=sys.stderr)
        return 1

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
