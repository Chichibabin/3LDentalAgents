from __future__ import annotations

from typing import Any

import gradio as gr

from oral_agent.config import Settings, load_settings
from oral_agent.orchestration.runner import run_turn
from oral_agent.ports import ensure_port_available

DISCLAIMER = "本系统用于口腔健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。"


class OralAgentApp:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or load_settings()

    def respond(self, message: str, history: list[dict[str, str]] | None, state: dict[str, Any] | None):
        history = history or []
        session = state or _empty_session()
        result = run_turn(message, session["messages"], session["slots"], self.settings)
        assistant_reply = result.get("final_answer", "抱歉，我暂时无法完成本轮判断。")
        updated_messages = session["messages"] + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": assistant_reply},
        ]
        updated_state = {"messages": updated_messages, "slots": result.get("slots", session["slots"]), "last_result": result}
        chat_history = history + [{"role": "user", "content": message}, {"role": "assistant", "content": assistant_reply}]
        trace_lines = [f"- `{event['agent']}` [{event['phase']}]: {event['message']}" for event in result.get("trace", [])]
        summary_payload = {
            "intent": result.get("intent", "unclear"),
            "risk_level": result.get("risk_level", "low"),
            "slots": result.get("slots", {}),
            "missing_evidence": result.get("missing_evidence", []),
            "clinical_summary": result.get("clinical_summary", ""),
            "care_plan": result.get("care_plan", []),
            "warning_signs": result.get("warning_signs", []),
            "stop_reason": result.get("stop_reason", ""),
        }
        return chat_history, updated_state, "\n".join(trace_lines), summary_payload

    def clear(self):
        return [], _empty_session(), "- 会话已清空", {}

    def build_ui(self) -> gr.Blocks:
        with gr.Blocks(title="口腔医疗多智能体问诊原型", analytics_enabled=False) as demo:
            gr.Markdown("# 口腔医疗多智能体问诊原型（Legacy Demo）")
            gr.Markdown(DISCLAIMER)
            chatbot = gr.Chatbot(type="messages", height=420, label="问诊对话")
            with gr.Row():
                message_box = gr.Textbox(label="输入你的口腔问题", scale=5)
                send_button = gr.Button("发送", variant="primary", scale=1)
            clear_button = gr.Button("清空会话")
            trace_panel = gr.Markdown("- 等待对话开始", label="智能体内部工作过程")
            summary_panel = gr.JSON(label="结构化病情摘要")
            session_state = gr.State(_empty_session())
            send_button.click(self.respond, [message_box, chatbot, session_state], [chatbot, session_state, trace_panel, summary_panel]).then(lambda: "", outputs=[message_box])
            message_box.submit(self.respond, [message_box, chatbot, session_state], [chatbot, session_state, trace_panel, summary_panel]).then(lambda: "", outputs=[message_box])
            clear_button.click(self.clear, outputs=[chatbot, session_state, trace_panel, summary_panel])
        return demo


def _empty_session() -> dict[str, Any]:
    return {"messages": [], "slots": {}, "last_result": {}}


def launch_legacy_demo(settings: Settings | None = None) -> None:
    app_settings = settings or load_settings()
    ensure_port_available(app_settings.app.host, app_settings.app.port)
    demo = OralAgentApp(app_settings).build_ui()
    demo.launch(server_name=app_settings.app.host, server_port=app_settings.app.port, debug=app_settings.app.debug, share=False)
