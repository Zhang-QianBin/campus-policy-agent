import argparse
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values, load_dotenv
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tracers.langchain import wait_for_all_tracers
from langchain_deepseek import ChatDeepSeek
from langgraph.errors import GraphRecursionError
from openai import APIError, APIStatusError
from pydantic import SecretStr

from scripts.paths import PROJECT_ROOT
from scripts.policy_agent import create_policy_agent
from scripts.policy_index import DEFAULT_INDEX_DIR, READY_FILE, local_embeddings, open_policy_retriever


DEEPSEEK_MODEL = "deepseek-flash"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="使用 DeepSeek 查询已登记的政策正文。")
    parser.add_argument("question", help="自然语言政策问题")
    parser.add_argument("--index-dir", type=Path, help="使用指定的 Chroma 索引目录")
    parser.add_argument("--trace", action="store_true", help="在标准错误流显示工具请求和结果")
    args = parser.parse_args(argv)
    if not args.question.strip():
        parser.error("请输入问题。")

    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        local_config = dotenv_values(PROJECT_ROOT / ".env", interpolate=False)
        api_key = (local_config.get("DEEPSEEK_API_KEY") or "").strip()
    if not api_key:
        print("请在项目 .env 或环境变量中设置 DEEPSEEK_API_KEY。", file=sys.stderr)
        return 2

    index_dir = args.index_dir or DEFAULT_INDEX_DIR
    retriever = None
    if args.index_dir is not None or (index_dir / READY_FILE).is_file():
        try:
            retriever = open_policy_retriever(index_dir, local_embeddings())
        except (ImportError, OSError, ValueError) as error:
            print(f"无法打开政策向量索引：{error}", file=sys.stderr)
            return 1

    model = ChatDeepSeek(
        model=DEEPSEEK_MODEL,
        api_key=SecretStr(api_key),
        base_url="https://api.deepseek.com",
        extra_body={"thinking": {"type": "disabled"}},
        max_tokens=1024,
        timeout=30,
        max_retries=0,
    )
    agent = create_policy_agent(model, retriever=retriever)
    run_id = uuid4()
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": args.question}]},
            config={"recursion_limit": 12, "run_id": run_id, "run_name": "policy_qa"},
        )
    except APIStatusError as error:
        print(f"DeepSeek 请求失败（HTTP {error.status_code}）。", file=sys.stderr)
        return 1
    except APIError as error:
        print(f"DeepSeek 请求失败（{type(error).__name__}）。", file=sys.stderr)
        return 1
    except GraphRecursionError:
        print("Agent 达到执行步数上限。", file=sys.stderr)
        return 1

    messages = result["messages"]
    if args.trace:
        print(f"Agent 运行编号 {run_id}", file=sys.stderr)
        for message in messages:
            if isinstance(message, AIMessage) and message.tool_calls:
                calls = json.dumps(message.tool_calls, ensure_ascii=False)
                print(f"工具请求 {calls}", file=sys.stderr)
            elif isinstance(message, ToolMessage):
                print(f"工具结果 {message.tool_call_id} {message.content}", file=sys.stderr)

    print(messages[-1].text)
    return 0


if __name__ == "__main__":
    load_dotenv(PROJECT_ROOT / ".env", interpolate=False)
    if not (os.getenv("LANGSMITH_API_KEY", "").strip() or os.getenv("LANGCHAIN_API_KEY", "").strip()):
        os.environ["LANGSMITH_TRACING"] = "false"
    try:
        raise SystemExit(main())
    finally:
        wait_for_all_tracers()
