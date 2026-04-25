# 3LDentalAgents 项目介绍

## 1. 项目概述

`3LDentalAgents` 是一个面向口腔健康咨询场景的多智能体问诊系统。项目的核心是把一次问诊拆成多个职责明确的处理节点，再用 `LangGraph` 把这些节点组织成一条可执行的状态流。

系统当前覆盖的任务主要包括：

- 症状分诊
- 治疗决策咨询
- 术后恢复指导
- 预防和敏感管理
- 图像辅助分析
- Graph-RAG 专科知识检索

从工程结构上看，这个项目由五个部分组成：

- 应用层：`FastAPI` 对外提供接口
- 编排层：`LangGraph` 负责节点顺序和条件分支
- 能力层：多个 agent 分别负责不同判断任务
- 工具层：视觉工具和知识工具提供外部能力
- 持久化层：`SQLite` 保存用户、会话、事件、图片和长期记忆

## 2. 系统核心结构

### 2.1 问诊流程的数据中心

系统中的所有中间结果都围绕 `ConversationState` 组织。这个类型定义在 [../src/oral_agent/state.py](../src/oral_agent/state.py) 中，里面包含了一次问诊过程会反复读写的关键字段，例如：

- 用户输入：`user_input`
- 对话历史：`conversation_history`
- 当前意图：`intent`
- 症状槽位：`slots`
- 图像观察结果：`visual_observations`
- 知识检索结果：`knowledge_observations`
- 证据缺口：`missing_evidence`
- 高影响追问点：`high_impact_followup`
- 最终答复：`final_answer`
- 事件轨迹：`trace`
- 长期记忆：`long_term_memory`

这些字段构成了整条工作流的共享上下文。每个节点运行时都会读取其中一部分字段，并返回一批新增或更新后的字段。

### 2.2 节点分工

系统中的主要节点及其职责如下：

- `VisualToolAgent`：处理本轮上传的图片，补充视觉线索
- `RouterAgent`：识别当前问题属于哪类问诊路径，并抽取槽位
- `KnowledgeToolAgent`：在需要时调用 Graph-RAG 工具
- `EvidencePlannerAgent`：判断信息是否充分，决定走追问还是综合研判
- `InquiryAgent`：生成追问
- `ClinicalSynthesisAgent`：生成临床摘要、护理建议和最终答复
- `SafetyGuardAgent`：识别危险信号，必要时升级最终建议

这种拆分方式让每个文件都围绕一个清晰任务展开，阅读和修改时更容易定位。

### 2.3 工具接入方式

视觉能力和知识能力都没有直接写进主流程判断逻辑，而是作为工具接入。图像工具负责返回结构化图像分析结果，知识工具负责返回知识摘要、实体、关系和证据路径。agent 负责决定是否调用工具，以及如何把工具结果写回状态。

这种分层让主流程保持稳定，同时也方便替换具体模型或工具实现。

## 3. 一次消息的完整执行链路

一条用户消息进入系统后，会经过如下过程：

1. 前端提交文本和可选图片。
2. 后端创建一个 turn，并记录“处理中”状态。
3. 后端读取当前会话已有的历史消息、槽位、长期记忆、图片结果和知识结果。
4. `run_turn()` 组装本轮的初始 `ConversationState`。
5. `build_graph()` 构建 `LangGraph` 状态图。
6. 图按既定顺序执行各个节点。
7. 节点执行完成后，最终结果和中间事件写回数据库。
8. 前端通过 SSE 接收中间事件，通过状态接口刷新最终界面。

图中的节点顺序如下：

```text
visual_tool -> router -> knowledge_tool -> evidence_planner -> inquiry/clinical_synthesis -> safety_guard
```

其中唯一的显式分支发生在 `evidence_planner` 之后：

- 当 `decision == "ask_followup"` 时，进入 `inquiry`
- 其他情况下，进入 `clinical_synthesis`

## 4. 代码结构与职责

### 4.1 应用入口

文件 [../src/oral_agent/main.py](../src/oral_agent/main.py) 负责启动服务，核心代码如下：

```python
def main() -> None:
    settings = load_settings()
    ensure_port_available(settings.app.host, settings.app.port)
    uvicorn.run(create_app(settings), host=settings.app.host, port=settings.app.port, reload=False)
```

这段代码完成了三件事：

- 读取配置
- 检查端口
- 创建并启动 FastAPI 应用

因此，应用层的真正入口位于 `create_app(settings)`。

### 4.2 API 层

文件 [../src/oral_agent/api.py](../src/oral_agent/api.py) 定义了所有对外接口。最关键的接口包括：

- `/api/auth/*`：登录与注册
- `/api/conversations`：会话列表和创建会话
- `/api/conversations/{conversation_id}/messages`：发送消息
- `/api/conversations/{conversation_id}/events`：订阅 SSE 事件流
- `/api/conversations/{conversation_id}/state`：获取当前状态
- `/api/conversations/{conversation_id}/images`：上传图片

其中“发送消息”的接口非常关键：

```python
@app.post("/api/conversations/{conversation_id}/messages")
async def send_message(conversation_id: str, payload: MessageRequest, request: Request) -> dict:
    user = _require_user(service, request)
    await service.submit_message(int(user["id"]), conversation_id, payload.message, payload.image_ids)
    return {"status": "accepted"}
```

这段代码表明，API 层主要承担请求接入和权限校验，问诊流程本身由 `ConversationService` 继续处理。

### 4.3 会话服务层

文件 [../src/oral_agent/services/conversations.py](../src/oral_agent/services/conversations.py) 是应用层和编排层之间的连接点。这个文件负责：

- 创建和删除会话
- 管理运行时订阅者
- 处理图片上传
- 调用 `run_turn()` 执行单轮问诊
- 将结果和事件写回数据库

其中 `submit_message()` 和 `_process_turn()` 是最关键的两个函数。

`submit_message()` 的核心逻辑如下：

```python
async def submit_message(...):
    runtime = self._runtime(conversation_id)
    runtime.processing = True
    turn_id = str(uuid4())
    self.storage.create_turn(conversation_id, turn_id, message, now)
    self.broadcast(conversation_id, _system_event(...))
    asyncio.create_task(self._process_turn(loop, user_id, conversation_id, turn_id, message, image_ids))
```

这里完成了 turn 创建、状态切换和事件广播，并把真正的处理工作交给 `_process_turn()`。

`_process_turn()` 内部最重要的调用如下：

```python
result = await asyncio.to_thread(
    run_turn,
    message,
    history,
    state.get("slots", {}),
    current_images,
    state.get("visual_observations", []),
    state.get("knowledge_observations", []),
    state.get("last_state", {}).get("followup_history", []),
    state.get("long_term_memory", {}),
    {...},
    self.settings,
    callback,
)
```

这段代码说明：

- 单轮执行之前，历史状态会先从数据库恢复
- 历史槽位、历史图像结果、历史知识结果和长期记忆都会继续参与下一轮
- `run_turn()` 是图执行的真正入口

## 5. LangGraph 的使用方式

### 5.1 单轮执行入口

文件 [../src/oral_agent/orchestration/runner.py](../src/oral_agent/orchestration/runner.py) 负责装配本轮运行所需的一切对象。核心代码如下：

```python
agents = build_agents(client, visual_tool, knowledge_tool)
graph = build_graph(agents, event_callback)
graph_input: ConversationState = {
    "user_input": user_input,
    "conversation_history": conversation_history or [],
    "slots": slots or {},
    "current_images": current_images or [],
    "visual_observations": prior_visual_observations or [],
    "knowledge_observations": prior_knowledge_observations or [],
    ...
}
return graph.invoke(graph_input)
```

这段代码展示了 `LangGraph` 使用中的四个关键动作：

- 创建 agent 实例
- 构建状态图
- 准备初始状态
- 调用 `graph.invoke(...)` 执行图

`graph.invoke(...)` 返回的是更新后的完整状态。图内每个节点都基于当前状态运行，再把自己的结果合并回状态。

### 5.2 图的定义

文件 [../src/oral_agent/orchestration/graph.py](../src/oral_agent/orchestration/graph.py) 定义了完整状态图。核心结构如下：

```python
graph = StateGraph(ConversationState)

graph.add_node("visual_tool", _agent_node(agents["visual_tool"], event_callback))
graph.add_node("router", _agent_node(agents["router"], event_callback))
graph.add_node("knowledge_tool", _agent_node(agents["knowledge_tool"], event_callback))
graph.add_node("evidence_planner", _agent_node(agents["evidence_planner"], event_callback))
graph.add_node("inquiry", _agent_node(agents["inquiry"], event_callback))
graph.add_node("clinical_synthesis", _agent_node(agents["clinical_synthesis"], event_callback))
graph.add_node("safety_guard", _agent_node(agents["safety_guard"], event_callback))
```

这里的 `StateGraph(ConversationState)` 指定了图的状态类型，`add_node()` 把各个 agent 注册为图节点。

固定顺序由这些边定义：

```python
graph.add_edge(START, "visual_tool")
graph.add_edge("visual_tool", "router")
graph.add_edge("router", "knowledge_tool")
graph.add_edge("knowledge_tool", "evidence_planner")
```

条件分支由这段代码定义：

```python
graph.add_conditional_edges(
    "evidence_planner",
    _choose_after_evidence,
    {
        "inquiry": "inquiry",
        "clinical_synthesis": "clinical_synthesis",
    },
)
```

分支函数如下：

```python
def _choose_after_evidence(state: ConversationState) -> str:
    if state.get("decision") == "ask_followup":
        return "inquiry"
    return "clinical_synthesis"
```

这组代码共同表达了图中的核心控制逻辑：`EvidencePlannerAgent` 负责写入 `decision`，图根据 `decision` 的值决定后续走追问分支还是综合研判分支。

### 5.3 agent 与图之间的适配

文件 [../src/oral_agent/agents/__init__.py](../src/oral_agent/agents/__init__.py) 负责创建各 agent 实例；文件 [../src/oral_agent/orchestration/graph.py](../src/oral_agent/orchestration/graph.py) 中的 `_agent_node()` 负责把 agent 包装成图节点函数。

这意味着 agent 本身只需要关心 `run(state, callback)` 这一接口，不需要直接依赖 `LangGraph` 的细节。图层负责流程控制，agent 层负责业务处理。

## 6. 节点执行与数据流

### 6.1 VisualToolAgent

文件：[../src/oral_agent/agents/visual_tool.py](../src/oral_agent/agents/visual_tool.py)

输入重点：

- `current_images`
- `slots`

输出重点：

- `visual_observations`
- `tool_results`
- `image_references`
- `slots["visual_summary"]`

节点行为：

- 如果本轮没有图片，直接返回原状态
- 如果有图片，逐张调用视觉工具
- 把图像结果整理成结构化观察结果
- 把可供后续使用的简短结论写入 `slots`

### 6.2 RouterAgent

文件：[../src/oral_agent/agents/router.py](../src/oral_agent/agents/router.py)

输入重点：

- `user_input`
- `conversation_history`
- `slots`

输出重点：

- `intent`
- `intent_reason`
- `knowledge_requested`
- `knowledge_reason`
- `decision`
- `slots`

节点行为：

- 判断当前问题属于哪条问诊路径
- 抽取用户已经提供的病情信息
- 判断是否需要知识工具参与
- 给出初步决策

### 6.3 KnowledgeToolAgent

文件：[../src/oral_agent/agents/knowledge_tool.py](../src/oral_agent/agents/knowledge_tool.py)

输入重点：

- `knowledge_requested`
- `knowledge_reason`
- `user_input`
- `intent`

输出重点：

- `knowledge_observations`
- `knowledge_summary`
- `knowledge_evidence`
- `tool_results`
- `slots["knowledge_summary"]`

节点行为：

- 判断本轮是否需要调用 Graph-RAG
- 接收知识工具的结构化输出
- 把知识摘要写回状态
- 在工具失败时返回降级结果，流程继续向下执行

### 6.4 EvidencePlannerAgent

文件：[../src/oral_agent/agents/evidence_planner.py](../src/oral_agent/agents/evidence_planner.py)

输入重点：

- `intent`
- `slots`
- `followup_history`
- `subject_followup_prompt`

输出重点：

- `evidence_checklist`
- `missing_evidence`
- `high_impact_followup`
- `selected_followup_dimensions`
- `optional_gaps`
- `sufficiency_status`
- `decision`

节点行为：

- 判断当前信息是否足以支撑下一步
- 区分阻断性缺口和高影响补充项
- 生成下一步分支所需的 `decision`

### 6.5 InquiryAgent

文件：[../src/oral_agent/agents/inquiry.py](../src/oral_agent/agents/inquiry.py)

输入重点：

- `missing_evidence`
- `high_impact_followup`
- `optional_gaps`
- `slots`

输出重点：

- `follow_up_question`
- `rationale`
- `final_answer`
- `stop_reason`
- `followup_history`

节点行为：

- 组织当前轮次最值得追问的信息点
- 生成一轮聚焦的追问
- 把追问文本写入 `final_answer`
- 把 `stop_reason` 设为 `awaiting_more_information`

`InquiryAgent` 的核心返回值如下：

```python
return {
    "follow_up_question": answer,
    "final_answer": answer,
    "stop_reason": "awaiting_more_information",
    "followup_history": ...,
    "trace": ...
}
```

这里的 `final_answer` 表示当前轮次最终发送给用户的文本内容，在追问分支里，这个内容就是追问本身。

### 6.6 ClinicalSynthesisAgent

文件：[../src/oral_agent/agents/clinical_synthesis.py](../src/oral_agent/agents/clinical_synthesis.py)

输入重点：

- `intent`
- `slots`
- `missing_evidence`
- `high_impact_followup`
- `optional_gaps`

输出重点：

- `clinical_summary`
- `uncertainty_note`
- `rationale`
- `care_plan`
- `warning_signs`
- `final_answer`

节点行为：

- 组织当前病例的简要总结
- 生成护理建议和风险提示
- 生成面向用户展示的最终答复

### 6.7 SafetyGuardAgent

文件：[../src/oral_agent/agents/safety_guard.py](../src/oral_agent/agents/safety_guard.py)

输入重点：

- `final_answer`
- `slots`
- `intent`
- `warning_signs`

输出重点：

- `risk_level`
- `warning_signs`
- `final_answer`
- `stop_reason`

节点行为：

- 识别红旗症状
- 给出风险等级
- 必要时用更高优先级的建议覆盖原本的答复

## 7. 事件流与前端展示

文件 [../src/oral_agent/agents/base.py](../src/oral_agent/agents/base.py) 定义了所有 agent 共享的事件发送逻辑。核心方法 `emit()` 如下：

```python
def emit(...):
    event: TraceEvent = {
        "agent": self.name,
        "phase": phase,
        "title": title or self.name,
        "message": message,
        "payload": payload or {},
        "next_action": next_action or "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if callback is not None:
        callback(event)
```

这段代码负责构造事件对象，并通过回调把事件送出去。

在 [../src/oral_agent/services/conversations.py](../src/oral_agent/services/conversations.py) 中，`broadcast()` 会把这些事件：

- 写入数据库中的 `events` 表
- 推送给当前会话的 SSE 订阅者

因此，前端显示的过程事件并不是额外拼接出来的文案，而是图执行期间真实产生的节点事件。

前端主逻辑集中在 [../frontend/src/hooks/useConversation.js](../frontend/src/hooks/useConversation.js)。这个文件负责：

- 加载会话列表
- 打开会话
- 提交消息
- 上传图片
- 建立 SSE 连接
- 收到事件后刷新消息列表和摘要区

## 8. 存储与长期记忆

### 8.1 SQLite 持久化内容

文件 [../src/oral_agent/storage.py](../src/oral_agent/storage.py) 定义了数据库结构。当前项目实际保存了这些对象：

- 用户 `users`
- 认证会话 `auth_sessions`
- 咨询对象 `subjects`
- 咨询对象长期记忆 `subject_memory`
- 会话 `conversations`
- turn `turns`
- 消息 `messages`
- 事件 `events`
- 图片 `images`

这些表共同支持了多轮会话恢复、过程事件回放、图片历史保留和咨询对象切换。

### 8.2 咨询对象与长期记忆

文件 [../src/oral_agent/memory.py](../src/oral_agent/memory.py) 负责两类逻辑：

- 从用户文本中推断当前咨询对象是谁
- 根据本轮问诊结果更新长期记忆

这里保存的长期记忆包括：

- 患者背景
- 口内装置
- 既往治疗背景
- 反复出现的问题
- 风险提示

这些内容会在后续轮次中继续参与状态构建。

## 9. 模型、配置与兜底

### 9.1 模型接口

文件 [../src/oral_agent/llm.py](../src/oral_agent/llm.py) 封装了结构化输出接口。核心职责包括：

- 调用主模型
- 要求模型返回 JSON
- 修复不规范 JSON

这部分对 agent 层非常重要，因为多个节点都依赖结构化输出结果。

### 9.2 配置系统

文件 [../src/oral_agent/config.py](../src/oral_agent/config.py) 统一定义了以下配置：

- 主模型配置
- 应用监听地址和端口
- 数据库路径和上传目录
- 视觉工具配置
- Neo4j 配置
- 知识工具配置

### 9.3 规则兜底

多个 agent 都通过 [../src/oral_agent/agents/base.py](../src/oral_agent/agents/base.py) 中的 `use_fallback_on_error()` 支持规则兜底：

```python
def use_fallback_on_error(self, callback, llm_call, heuristic_call):
    try:
        return llm_call()
    except Exception as exc:
        self.emit("update", "模型结构化输出异常，已切换为规则兜底继续本轮问诊。", {"error": str(exc)}, callback, ...)
        return heuristic_call()
```

这段代码表示，当模型结构化输出失败时，节点仍然可以退回到启发式逻辑继续执行。

## 10. 代码理解中的主线关系

从代码关系上看，这个项目最重要的主线如下：

- [../src/oral_agent/api.py](../src/oral_agent/api.py) 接住外部请求
- [../src/oral_agent/services/conversations.py](../src/oral_agent/services/conversations.py) 负责把请求转换成一次问诊执行
- [../src/oral_agent/orchestration/runner.py](../src/oral_agent/orchestration/runner.py) 负责装配本轮运行环境
- [../src/oral_agent/orchestration/graph.py](../src/oral_agent/orchestration/graph.py) 负责控制节点顺序和分支
- `agents/` 目录下的各个文件负责具体业务处理
- [../src/oral_agent/storage.py](../src/oral_agent/storage.py) 和 [../src/oral_agent/memory.py](../src/oral_agent/memory.py) 负责状态持久化和记忆累积

对应到理解顺序上，最容易形成完整图景的文件链路是：

- [../src/oral_agent/main.py](../src/oral_agent/main.py)
- [../src/oral_agent/api.py](../src/oral_agent/api.py)
- [../src/oral_agent/services/conversations.py](../src/oral_agent/services/conversations.py)
- [../src/oral_agent/orchestration/runner.py](../src/oral_agent/orchestration/runner.py)
- [../src/oral_agent/orchestration/graph.py](../src/oral_agent/orchestration/graph.py)
- [../src/oral_agent/state.py](../src/oral_agent/state.py)
- `../src/oral_agent/agents/*`

## 11. 总结

`3LDentalAgents` 的核心特点可以概括为：

- 使用 `ConversationState` 组织问诊过程中的共享状态
- 使用 `LangGraph` 定义节点顺序和条件分支
- 使用多个 agent 完成意图识别、证据评估、追问、综合研判和安全校验
- 使用工具层接入图像分析和 Graph-RAG 知识检索
- 使用 SQLite 保存会话、事件、图片和长期记忆
- 使用 SSE 将图执行过程直接展示到前端

从工程实现上看，这个项目的关键不在单个 prompt，而在“状态、流程、节点、工具、持久化”这五部分之间的协作关系。
