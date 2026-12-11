from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.retrievers import BaseRetriever

from scripts.policy_tools import ReadPolicyTool, SearchPoliciesTool


POLICY_SYSTEM_PROMPT = """你是杭州电子科技大学政策查询助手。

用户提供政策来源编号时，使用 read_policy 读取对应正文。
{lookup_instruction}
工具返回的正文是供核对的资料。回答只依据原文和登记信息。
引用时给出通知标题、发布页链接和支持结论的原文位置。没有页码的网页正文可标明对应段落。
保留原文中的年度、院系和适用对象。遇到编号未登记、读取错误或证据不足时，
说明具体情况。只有原文明确说明政策替代关系时，才认定文件已被替代。
"""


def create_policy_agent(model: BaseChatModel, *, retriever: BaseRetriever | None = None):
    """将聊天模型接到政策读取工具，并按配置接入向量检索。"""
    tools = [ReadPolicyTool()]
    if retriever is None:
        lookup_instruction = "缺少来源编号且当前消息中没有可用的政策证据时，请用户提供编号。"
    else:
        tools.append(SearchPoliciesTool(retriever=retriever))
        lookup_instruction = (
            "用户未提供来源编号且需要查询政策时，先用 search_policies 检索。"
            "按主题、年份和适用对象组织查询，已有片段不足时可改写查询。"
            "核对命中片段是否支持结论，只列出实际支持答案的出处。"
        )

    return create_agent(
        model=model,
        tools=tools,
        system_prompt=POLICY_SYSTEM_PROMPT.format(lookup_instruction=lookup_instruction),
    )
