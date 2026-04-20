# 3LDentalAgents 应用部署说明

## 1. 部署方式概览

当前项目采用“开发阶段本地直跑 + 正式试用阶段 Docker 常驻”的部署方式。本文档主要面向：

- A 服务器上的应用启动与本机验证
- 正式公网试用所需的 Docker 化部署

当前正式公网入口不再直接暴露 `4173` 与 `7860`，而是通过 A 上的 Docker 网关与 FRP 映射到公网服务器 B。对应公网方案请参考：

- [DEPLOY_FRP_BRIDGE.md](/home/sjqi/3LDentalAgents/docs/DEPLOY_FRP_BRIDGE.md)

应用层的核心组成如下：

- 后端：`FastAPI`
- 前端：`Vite` 构建后的静态资源
- 开发环境：`conda` 环境 `oral-agent-lg`

当前系统采用“开发与部署分离”的运行策略：

- 开发与本机验证：使用 `conda + tmux` 直接运行，便于快速调试
- 正式试用与公网服务：使用 `Docker Compose` 运行后端与前端网关，依赖容器重启策略保持常驻
- Neo4j 知识图谱服务：使用 Docker 部署
- 视觉感知工具：作为独立模型服务单独部署

这意味着当前系统仍然是一个“混合部署”结构，但应用层的正式对外服务已经切换为 Docker 常驻方案。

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

## 3. 开发模式启动应用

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

## 6. 正式试用阶段的 Docker 部署

正式部署推荐使用以下命令：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent_docker.sh start
```

该脚本会：

- 自动停止旧的 `tmux` 前后端进程，避免端口冲突
- 使用 `docker compose` 构建并启动后端容器
- 使用 `docker compose` 构建并启动前端网关容器
- 让服务在 Docker 重启策略下自动恢复

常用命令：

```bash
bash scripts/deploy_oral_agent_docker.sh start
bash scripts/deploy_oral_agent_docker.sh stop
bash scripts/deploy_oral_agent_docker.sh restart
bash scripts/deploy_oral_agent_docker.sh status
bash scripts/deploy_oral_agent_docker.sh logs
bash scripts/deploy_oral_agent_docker.sh health
```

## 7. 为什么开发阶段仍保留非 Docker 方式

开发阶段仍保留非 Docker 的启动方式，主要原因有：

1. 项目仍处于研究原型阶段，开发过程中的代码与依赖调整频繁
2. 直接使用本地环境更便于调试 Python 依赖、配置文件与模型服务联调
3. 正式公网试用已经切换到 Docker，因此开发侧无需再强制使用同一套容器流程
4. Neo4j 与视觉工具本身已有独立部署路径，开发阶段保持轻量更利于迭代

因此，目前采用的是：

- 开发阶段的应用层：本地环境直接运行
- 正式试用阶段的应用层：Docker Compose 常驻运行
- 图数据库层：Docker
- 模型服务层：独立服务

如果后续有更强的迁移、复现或自动运维需求，可以再将前后端进一步封装为 Docker Compose 或 `systemd` 服务。
