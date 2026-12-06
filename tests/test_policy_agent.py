import json
import unittest

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import Field

from scripts.policy_agent import create_policy_agent


NOTICE_URL = "https://i.hdu.edu.cn/mnews/_s2/c4/db/c50a50395/page.psp"


class ScriptedToolCallingModel(GenericFakeChatModel):
    received_messages: list[list[BaseMessage]] = Field(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.received_messages.append(messages)
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


class PolicyAgentTests(unittest.TestCase):
    def invoke_with_scripted_answer(self, question, answer):
        model = ScriptedToolCallingModel(messages=iter([
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "read_policy",
                    "args": {"source_id": "policy-002"},
                    "id": "call-policy-002",
                }],
            ),
            AIMessage(content=answer),
        ]))
        agent = create_policy_agent(model)
        result = agent.invoke({"messages": [HumanMessage(content=question)]})
        return model.received_messages, result["messages"]

    def test_q002_tool_evidence_is_passed_to_the_next_model_call(self):
        question = "请读 policy-002。第42届运动会调整到哪两天？"
        answer = f"调整为2026年11月10日至11日。来源：[调整通知]({NOTICE_URL}) 正文。"

        model_inputs, messages = self.invoke_with_scripted_answer(question, answer)

        self.assertEqual(len(model_inputs), 2)
        self.assertIsInstance(model_inputs[0][0], SystemMessage)
        self.assertEqual(model_inputs[0][1].content, question)
        self.assertEqual(messages[1].tool_calls[0]["args"], {"source_id": "policy-002"})
        tool_message = model_inputs[1][-1]
        self.assertIsInstance(tool_message, ToolMessage)
        self.assertEqual(tool_message.tool_call_id, "call-policy-002")
        tool_result = json.loads(tool_message.content)
        self.assertEqual(tool_result["status"], "ok")
        self.assertEqual(tool_result["page_url"], NOTICE_URL)
        self.assertIn("调整到11月10日至11日", tool_result["records"][0]["text"])
        self.assertEqual(messages[-1].content, answer)

    def test_exact_time_question_keeps_the_notice_as_evidence(self):
        question = "请查 policy-002。运动会几点开幕？"
        answer = f"通知给出了举办日期，未提供具体开幕时刻。来源：[调整通知]({NOTICE_URL}) 正文。"

        _, messages = self.invoke_with_scripted_answer(question, answer)

        tool_message = messages[-2]
        self.assertIsInstance(tool_message, ToolMessage)
        evidence = json.loads(tool_message.content)
        self.assertEqual(evidence["page_url"], NOTICE_URL)
        self.assertNotIn("开幕", evidence["records"][0]["text"])
        self.assertEqual(messages[-1].content, answer)
