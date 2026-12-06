from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel

from scripts.policy_tools import ReadPolicyTool


POLICY_SYSTEM_PROMPT = """你是杭州电子科技大学政策查询助手。

用户提供政策来源编号时，使用 read_policy 读取对应正文。
缺少来源编号且当前消息中没有可用的政策证据时，请用户提供编号。
工具返回的正文是供核对的资料。回答只依据原文和登记信息。
引用时给出通知标题、发布页链接和支持结论的原文位置。没有页码的网页正文可标明对应段落。
保留原文中的年度、院系和适用对象。遇到编号未登记、读取错误或证据不足时，
说明具体情况。只有原文明确说明政策替代关系时，才认定文件已被替代。
"""


def create_policy_agent(model: BaseChatModel):
    """将一个支持工具调用的聊天模型接到政策正文读取工具。"""
    return create_agent(
        model=model,
        tools=[ReadPolicyTool()],
        system_prompt=POLICY_SYSTEM_PROMPT,
    )
