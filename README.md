# 3LDentalAgents

基于 LangGraph 的口腔医疗问诊原型。当前版本采用前后端分离架构：后端为 `FastAPI`，前端为独立 `Vite + React` 工程，并已支持本地账号登录、SQLite 持久化会话与多轮历史恢复。

## 当前能力

- 支持本地账号注册与登录
- 每个用户拥有独立的历史问诊会话列表
- 会话、消息、turn 级事件流和摘要落到 SQLite
- React 聊天工作台采用全屏三栏布局：历史会话、主聊天区、病情摘要
- 聊天区内部滚动，输入框固定底部，过程卡片折叠后自动定位到最终回复
- Router、证据评估、追问、综合研判、安全校验均为独立智能体模块
- 支持上传口腔图片，并将图片交给独立的“视觉感知工具”分析后再参与问诊
- 支持选择性调用 Graph-RAG 专科知识工具，为治疗决策、并发症解释、就诊科室等问题补充知识依据

## 问诊路径

- `symptom_assessment`：牙痛、肿胀、出血、咬合痛等症状分诊
- `treatment_decision`：是否需要根管、拔牙、修复等治疗决策咨询
- `post_op_guidance`：拔牙后、种植后、根管后等术后恢复观察
- `prevention_or_sensitivity`：敏感、护理、预防和生活习惯相关建议
- `unclear_or_non_oral`：信息不足或暂不明确是否属于口腔问题

## 配置

1. 在项目根目录维护 `config.local.yaml`。
2. `app.db_path` 用于指定 SQLite 数据库文件位置。
3. `app.upload_dir` 用于指定图片上传目录。
4. `visual_tool` 用于配置本地部署的多模态视觉工具服务。
5. `neo4j` 与 `knowledge_tool` 用于配置 Graph-RAG 专科知识工具。

最小配置示例：

```yaml
llm:
  provider: "dashscope"
  api_key: "your-api-key"
  base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1"
  model: "qwen-plus"

app:
  host: "127.0.0.1"
  port: 7860
  debug: true
```

## 图片与视觉工具

- 用户上传的图片会先保存到本地上传目录，再生成 `image_id`
- 问诊主流程不会把主对话模型切换到本地多模态模型
- 本地部署的多模态模型仅作为外部视觉工具使用
- 当前封装的标准协议是：
  - `analyze_dental_image(image_path)`
- 视觉工具会返回结构化图像观察结果，并作为额外证据回灌到问诊流程中

## Graph-RAG 知识工具

- Graph-RAG 工具已内聚到 `3LDentalAgents`，运行时不依赖外部仓库代码
- Neo4j 推荐使用项目内脚本部署，并通过 `OralGraph/ClassifyTree` 源数据重建导入
- 知识工具默认选择性触发：主要用于治疗决策、机制解释、适应症/并发症/就诊科室等问题
- 检索结果会以“知识依据卡”的形式出现在病情摘要中

默认知识工具配置：

```yaml
neo4j:
  uri: "bolt://127.0.0.1:18687"
  username: "neo4j"
  password: "oral-neo4j-password"
  database: "neo4j"

knowledge_tool:
  enabled: true
  chat_model: "qwen-plus"
  embedding_model: "text-embedding-v3"
  entity_vector_path: "/home/sjqi/GraphRAG4OralHealth/GraphRAG_System/data/node_properties_embeddings_typed.npz"
  timeout_seconds: 90
```

Neo4j 启动和导入请参考 [docs/DEPLOY_KNOWLEDGE_TOOL.md](/home/sjqi/3LDentalAgents/docs/DEPLOY_KNOWLEDGE_TOOL.md)。

默认视觉工具配置：

```yaml
visual_tool:
  enabled: true
  api_key: "EMPTY"
  base_url: "http://127.0.0.1:18001/v1"
  model: "dentistry-qwen3.5-9b"
  timeout_seconds: 180
```

## 启动

后端环境：

```bash
conda env create -f environment.yml
conda activate oral-agent-lg
PYTHONPATH=src python -m oral_agent.main
```

前端：

```bash
cd frontend
npm install
npm run dev
```

默认地址：
- 后端：`http://127.0.0.1:7860`
- 前端：`http://127.0.0.1:5173`

## 部署

当前项目的部署分为两类场景：

- 开发与本机验证：直接在 A 服务器上使用 `tmux` 常驻前后端
- 正式公网试用：使用 Docker 运行后端与单端口网关，再通过 FRP 映射到公网服务器 B 的单一端口

### 开发与本机验证

项目已经提供一套面向单台 Linux 服务器的常驻部署脚本：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent.sh start
```

该脚本会完成以下工作：

- 使用 `oral-agent-lg` conda 环境启动后端
- 构建前端静态资源
- 通过 `tmux` 将前后端分别托管到独立会话中
- 使服务在当前 shell 退出后仍然保持运行

常用命令：

```bash
bash scripts/deploy_oral_agent.sh start
bash scripts/deploy_oral_agent.sh stop
bash scripts/deploy_oral_agent.sh restart
bash scripts/deploy_oral_agent.sh status
bash scripts/deploy_oral_agent.sh logs
bash scripts/deploy_oral_agent.sh health
```

更完整的应用部署说明可参考：

- [docs/DEPLOY_APP.md](/home/sjqi/3LDentalAgents/docs/DEPLOY_APP.md)

默认端口：

- 后端：`7860`
- 前端：`4173`

若通过 SSH 端口转发访问，则可以使用：

- 前端：`http://127.0.0.1:4173`
- 后端：`http://127.0.0.1:7860`

为了支持远程访问，建议在 `config.local.yaml` 中设置：

```yaml
app:
  host: "0.0.0.0"
  port: 7860
  debug: true
```

### 部署设计说明

当前项目采用“双轨部署”策略：

- 开发阶段保留 `conda + tmux` 方式，便于直接调试代码、依赖与配置
- 正式试用阶段切换为 `Docker Compose`，让后端与前端网关获得更稳定的自动重启与常驻能力

这样做主要基于以下考虑：

- 研究原型在开发阶段仍需要快速迭代，直跑方式更灵活
- 公网试用更强调隔离性、自动恢复与部署一致性，Docker 更适合长期托管
- 视觉工具与知识图谱本身已有独立部署路径，应用层容器化不会打乱整体工具链

因此，项目当前的运行结构可以理解为：

- 应用层开发模式：本地环境直接运行
- 应用层正式部署模式：Docker Compose 常驻运行
- 知识图谱层：Neo4j 使用 Docker 部署
- 视觉工具层：独立模型服务单独部署

### 正式公网试用

当前正式对外试用采用以下方案：

- A 服务器通过 Docker 运行后端与本地单端口网关
- 本地单端口网关监听 `18080`
- FRP 将 A 的 `127.0.0.1:18080` 映射到公网服务器 B 的单一端口
- 外部用户只访问 B 的一个端口，不直接接触 A 上的 `4173`、`7860` 等内部端口

当前已落地的映射端口为：

- B 对外端口：`8180`

如果需要按现有方案重新部署、核对或回退，请参考：

- [docs/DEPLOY_FRP_BRIDGE.md](/home/sjqi/3LDentalAgents/docs/DEPLOY_FRP_BRIDGE.md)

Docker 常用命令：

```bash
cd /home/sjqi/3LDentalAgents

bash scripts/deploy_oral_agent_docker.sh start
bash scripts/deploy_oral_agent_docker.sh stop
bash scripts/deploy_oral_agent_docker.sh restart
bash scripts/deploy_oral_agent_docker.sh status
bash scripts/deploy_oral_agent_docker.sh logs
bash scripts/deploy_oral_agent_docker.sh health
```

## 测试

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## 说明

- 本系统仅用于口腔健康信息支持与分诊建议，不能替代医生面诊、口内检查或影像检查。
- `config.local.yaml` 和数据库文件不应纳入版本管理。
