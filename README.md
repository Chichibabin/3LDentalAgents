# 3LDentalAgents

基于 LangGraph 的口腔医疗多智能体问诊原型。当前版本采用真正的前后端分离架构：后端为 `FastAPI`，前端为独立 `Vite + React` 工程；同时保留 `Gradio` 作为 legacy demo。

## 配置

1. 查看 `config.example.yaml` 了解配置格式。
2. 在项目根目录维护 `config.local.yaml`，显式填写真实 DashScope API Key。
3. 应用默认只从 `config.local.yaml` 读取配置。

## Conda 环境

```bash
conda env create -f environment.yml
conda activate oral-agent-lg
```

如果环境已经创建过，建议同步依赖：

```bash
conda activate oral-agent-lg
conda install "numpy<2"
```

## 启动后端

```bash
PYTHONPATH=src python -m oral_agent.main
```

后端默认运行在 `http://127.0.0.1:7860`。

## 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端默认运行在 `http://127.0.0.1:5173`，并通过 SSE 连接后端事件流。

## 当前能力

- 每个智能体独立模块化组织
- LangGraph 编排层独立封装
- FastAPI API：创建会话、提交消息、订阅实时事件流、获取当前状态
- React 聊天界面内嵌事件流，单轮完成后自动折叠
- 页面内“开发者模式”开关，本地持久化保存
- 结构化病情摘要抽屉
- Legacy Gradio demo 可用于快速 smoke test

## 目录结构

- `src/oral_agent/agents/`: 各个智能体模块
- `src/oral_agent/orchestration/`: LangGraph 编排与单轮运行入口
- `src/oral_agent/services/`: 会话与事件流服务
- `src/oral_agent/api.py`: FastAPI 应用入口
- `frontend/`: 独立 React 前端工程
- `src/oral_agent/app.py`: legacy Gradio demo

## 说明

本系统仅用于口腔健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。
