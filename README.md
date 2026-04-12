# 3LDentalAgents

基于 LangGraph 的口腔医疗多智能体问诊原型，当前版本已经切换到 `FastAPI + 前后端分离` 底座，并保留 `Gradio` 作为 legacy demo。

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

## 启动前后端一体开发版

```bash
PYTHONPATH=src python -m oral_agent.main
```

默认访问 `http://127.0.0.1:7860`。

## 当前能力

- 每个智能体独立模块化组织
- LangGraph 编排层独立封装
- FastAPI API：创建会话、提交消息、订阅实时事件流、获取当前状态
- 前端时间线实时显示智能体动作摘要
- 结构化病情摘要与多轮槽位维护
- Legacy Gradio demo 仍可保留作快速 smoke test

## 目录结构

- `src/oral_agent/agents/`: 各个智能体模块
- `src/oral_agent/orchestration/`: LangGraph 编排与单轮运行入口
- `src/oral_agent/services/`: 会话与事件流服务
- `src/oral_agent/web/`: 前端静态资源
- `src/oral_agent/app.py`: legacy Gradio demo
- `src/oral_agent/api.py`: FastAPI 应用入口

## 说明

本系统仅用于口腔健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。
