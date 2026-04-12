# 3LDentalAgents

基于 LangGraph 的口腔医疗问诊原型。当前版本采用前后端分离架构：后端为 `FastAPI`，前端为独立 `Vite + React` 工程，用于口腔健康信息支持与分诊建议展示。

## 项目目标

当前阶段聚焦三件事：
- 支持用户围绕口腔疼痛、肿胀、术后恢复等问题进行多轮对话
- 在对话过程中展示多智能体的处理步骤，便于理解与调试
- 为后续接入用户体系、历史记录和健康档案打下清晰的工程结构

当前问诊路径包括：
- `symptom_assessment`：牙痛、肿胀、出血、咬合痛等症状分诊
- `treatment_decision`：是否需要根管、拔牙、修复等治疗决策咨询
- `post_op_guidance`：拔牙后、种植后、根管后等术后恢复观察
- `prevention_or_sensitivity`：冷热酸甜刺激敏感、日常护理和预防建议
- `unclear_or_non_oral`：信息不足或暂不明确是否属于口腔问题

## 配置

1. 查看 `config.example.yaml` 了解配置格式。
2. 在项目根目录维护 `config.local.yaml`，显式填写真实 DashScope API Key。
3. 应用默认只从 `config.local.yaml` 读取配置。

## 运行环境

创建并进入后端环境：

```bash
conda env create -f environment.yml
conda activate oral-agent-lg
```

如果环境已经创建过，建议同步依赖：

```bash
conda activate oral-agent-lg
conda install "numpy<2"
```

## 启动方式

启动后端：

```bash
PYTHONPATH=src python -m oral_agent.main
```

后端默认运行在 `http://127.0.0.1:7860`。

启动前端：

```bash
cd frontend
npm install
npm run dev
```

前端默认运行在 `http://127.0.0.1:5173`，通过 SSE 连接后端事件流。

## 目录结构

- `src/oral_agent/agents/`: 各个智能体模块
- `src/oral_agent/orchestration/`: LangGraph 编排与单轮执行入口
- `src/oral_agent/services/`: 会话与事件流服务
- `src/oral_agent/api.py`: FastAPI 应用入口
- `frontend/`: 独立 React 前端工程
- `tests/`: 后端单元测试与接口测试

## 当前能力

- 每个智能体独立模块化组织
- LangGraph 编排层独立封装
- Router、证据评估、追问、综合研判、安全校验均使用独立提示词模板
- 证据门槛按意图路径区分阻断性缺口和可选补充信息
- FastAPI API：创建会话、提交消息、订阅实时事件流、获取当前状态
- React 聊天界面内嵌事件流，单轮完成后自动折叠
- 页面内调试信息开关，本地持久化保存
- 结构化病情摘要抽屉

## 测试

在后端环境中运行：

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## 说明

- 本系统仅用于口腔健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。
- `config.local.yaml` 不应纳入版本管理。
