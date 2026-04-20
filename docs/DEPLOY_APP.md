# 3LDentalAgents 应用部署说明

## 1. 部署方式概览

当前项目采用“前后端分离 + 本地环境常驻”的部署方式。本文档主要面向：

- A 服务器上的应用启动与本机验证
- 为正式公网试用做前置准备

当前正式公网入口不再直接暴露 `4173` 与 `7860`，而是通过 A 上的单端口网关与 FRP 映射到公网服务器 B。对应公网方案请参考：

- [DEPLOY_FRP_BRIDGE.md](/home/sjqi/3LDentalAgents/docs/DEPLOY_FRP_BRIDGE.md)

应用层本身的核心组成如下：

- 后端：`FastAPI`
- 前端：`Vite` 构建后的静态资源
- 后端环境：`conda` 环境 `oral-agent-lg`
- 常驻方式：`tmux`

其中：

- 应用层本身未使用 Docker
- Neo4j 知识图谱服务使用 Docker 部署
- 视觉感知工具作为独立模型服务单独部署

这意味着当前系统是一个“混合部署”结构，而不是全部封装进单一容器。

## 2. 启动前准备

### 2.1 配置文件

在项目根目录维护 `config.local.yaml`，至少保证以下字段正确：

```yaml
llm:
  provider: "dashscope"
  api_key: "your-api-key"
  base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1"
  model: "qwen3.5-27b"

app:
  host: "0.0.0.0"
  port: 7860
  debug: true

visual_tool:
  enabled: true
  api_key: "EMPTY"
  base_url: "http://127.0.0.1:18001/v1"
  model: "dentistry-qwen3.5-9b"
  timeout_seconds: 180
```

若需要使用 Graph-RAG 知识工具，还应补充：

```yaml
neo4j:
  uri: "bolt://127.0.0.1:18687"
  username: "neo4j"
  password: "oral-neo4j-password"
  database: "neo4j"

knowledge_tool:
  enabled: true
  chat_model: "qwen3.5-27b"
  embedding_model: "text-embedding-v3"
  entity_vector_path: "/home/sjqi/3LDentalAgents/src/oral_agent/tools/data/node_properties_embeddings_typed.npz"
  timeout_seconds: 90
```

### 2.2 依赖服务

应用启动前，建议确保以下服务可用：

- 视觉工具服务：`http://127.0.0.1:18001/v1`
- Neo4j：`bolt://127.0.0.1:18687`

Neo4j 启动与导入请参考：

- [DEPLOY_KNOWLEDGE_TOOL.md](/home/sjqi/3LDentalAgents/docs/DEPLOY_KNOWLEDGE_TOOL.md)

## 3. 启动应用

项目已提供一键部署脚本：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent.sh start
```

脚本会完成：

- 启动后端
- 构建前端
- 通过 `tmux` 常驻托管前后端服务

默认端口：

- 后端：`7860`
- 前端：`4173`

## 4. 常用命令

```bash
cd /home/sjqi/3LDentalAgents

bash scripts/deploy_oral_agent.sh start
bash scripts/deploy_oral_agent.sh stop
bash scripts/deploy_oral_agent.sh restart
bash scripts/deploy_oral_agent.sh status
bash scripts/deploy_oral_agent.sh logs
bash scripts/deploy_oral_agent.sh health
```

## 5. 本机访问方式

本机调试或通过 SSH 端口转发访问时，可使用：

- 前端：`http://127.0.0.1:4173`
- 后端：`http://127.0.0.1:7860`

如需正式对外试用，请不要直接依赖上述端口，而应使用：

- A 本地单端口网关：`18080`
- FRP 对外映射后的 B 端口：`8180`

## 6. 为什么当前没有把应用整体放进 Docker

当前没有将前后端整体容器化，主要原因有：

1. 项目仍处于研究原型阶段，部署目标首先是“稳定可用、便于调试”
2. 后端依赖的本地环境、视觉工具和知识图谱服务已经分别完成验证，继续沿用现有服务器环境更直接
3. 前端是标准静态资源，不需要复杂的容器编排即可稳定提供访问
4. 当前部署中真正最适合容器化的部分是 Neo4j，而这部分已经通过 Docker 独立管理

因此，目前采用的是：

- 应用层：本地环境直接运行
- 图数据库层：Docker
- 模型服务层：独立服务

如果后续有更强的迁移、复现或自动运维需求，可以再将前后端进一步封装为 Docker Compose 或 `systemd` 服务。
