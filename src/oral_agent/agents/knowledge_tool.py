from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.utils import conversation_text
from oral_agent.state import ConversationState
from oral_agent.tools import OralKnowledgeTool, execute_tool_call


class KnowledgeToolAgent(BaseAgent):
    name = "Knowledge Tool"

    def __init__(self, tool: OralKnowledgeTool | None = None):
        self.tool = tool

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        if not state.get("knowledge_requested"):
            return state
        if self.tool is None:
            tool_results = list(state.get("tool_results", []))
            degraded = {
                "tool_name": "retrieve_oral_knowledge",
                "tool_version": "1.0",
                "status": "error",
                "knowledge_summary": "当前环境尚未完成 Graph-RAG 工具初始化，本轮将仅基于已有问诊信息继续分析。",
                "resolved_entities": [],
                "resolved_relations": [],
                "evidence_nodes": [],
                "evidence_paths": [],
                "limitations": ["知识工具当前不可用，请检查 Neo4j、向量索引与依赖配置。"],
                "confidence": "low",
                "raw_response": "",
                "error_code": "tool_unavailable",
                "error_message": "Graph-RAG 工具未初始化成功。",
                "latency_ms": 0,
            }
            tool_results.append(
                {
                    "tool_name": "retrieve_oral_knowledge",
                    "tool_version": "1.0",
                    "status": "error",
                    "result": degraded,
                    "raw_response": "",
                    "error_code": "tool_unavailable",
                    "error_message": "Graph-RAG 工具未初始化成功。",
                    "latency_ms": 0,
                }
            )
            observations = list(state.get("knowledge_observations", []))
            observations.append(degraded)
            return {
                "knowledge_observations": observations,
                "tool_results": tool_results,
                "trace": self.append_event(
                    state,
                    "update",
                    "Graph-RAG 工具当前不可用，已自动降级为基于问诊信息继续处理。",
                    degraded,
                    callback,
                    title="知识工具降级",
                    next_action="继续证据评估",
                ),
            }

        self.emit(
            "start",
            "当前问题涉及专科依据或机制解释，正在调用 Graph-RAG 知识工具。",
            {"knowledge_reason": state.get("knowledge_reason", "")},
            callback,
            title="知识工具调用",
            next_action="检索图谱实体、关系与支撑证据",
        )
        result, tool_result = execute_tool_call(
            tool_name=self.tool.TOOL_NAME,
            tool_version=self.tool.TOOL_VERSION,
            timeout_seconds=self.tool.settings.knowledge_tool.timeout_seconds,
            operation=lambda: self.tool.retrieve_oral_knowledge(
                state.get("user_input", ""),
                intent=state.get("intent", ""),
                conversation=conversation_text(state),
            ),
        )
        observations = list(state.get("knowledge_observations", []))
        tool_results = list(state.get("tool_results", []))
        tool_results.append(tool_result)

        if result is None:
            degraded = {
                "tool_name": self.tool.TOOL_NAME,
                "tool_version": self.tool.TOOL_VERSION,
                "status": "error",
                "knowledge_summary": "Graph-RAG 知识工具未能在本轮完成检索，系统将继续基于已有问诊信息作答。",
                "resolved_entities": [],
                "resolved_relations": [],
                "evidence_nodes": [],
                "evidence_paths": [],
                "limitations": [tool_result.get("error_message", "知识工具执行失败。")],
                "confidence": "low",
                "raw_response": tool_result.get("raw_response", ""),
                "error_code": tool_result.get("error_code", ""),
                "error_message": tool_result.get("error_message", ""),
                "latency_ms": tool_result.get("latency_ms", 0),
            }
            observations.append(degraded)
            return {
                "knowledge_observations": observations,
                "tool_results": tool_results,
                "trace": self.append_event(
                    state,
                    "update",
                    "知识工具未能完成本轮检索，已自动降级为基于已有病史继续问诊。",
                    degraded,
                    callback,
                    title="知识工具降级",
                    next_action="继续证据评估",
                ),
            }

        observations.append(result)
        merged_slots = dict(state.get("slots", {}))
        if result.get("knowledge_summary"):
            merged_slots["knowledge_summary"] = result["knowledge_summary"]
        payload = {
            "knowledge_summary": result.get("knowledge_summary", ""),
            "resolved_entities": result.get("resolved_entities", []),
            "resolved_relations": result.get("resolved_relations", []),
            "limitations": result.get("limitations", []),
        }
        return {
            "slots": merged_slots,
            "knowledge_observations": observations,
            "knowledge_summary": result.get("knowledge_summary", ""),
            "knowledge_evidence": {
                "entities": result.get("resolved_entities", []),
                "relations": result.get("resolved_relations", []),
                "nodes": result.get("evidence_nodes", []),
                "paths": result.get("evidence_paths", []),
            },
            "tool_results": tool_results,
            "trace": self.append_event(
                state,
                "complete",
                "Graph-RAG 已返回本轮可参考的专科知识依据，相关摘要会参与后续判断。",
                payload,
                callback,
                title="知识工具完成",
                next_action="继续证据评估",
            ),
        }
