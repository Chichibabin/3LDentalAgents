# Graph-RAG 知识工具部署说明

## 1. 准备 Neo4j

项目内已提供脚本：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_neo4j.sh start
```

默认配置：

- HTTP: `http://127.0.0.1:18474`
- BOLT: `bolt://127.0.0.1:18687`
- 用户名: `neo4j`
- 密码: `oral-neo4j-password`

查看状态与日志：

```bash
bash scripts/deploy_oral_neo4j.sh status
bash scripts/deploy_oral_neo4j.sh logs
```

## 2. 导入口腔知识图谱

默认会从已有的 `GraphRAG4OralHealth/OralGraph/ClassifyTree` 源数据重建导入：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_neo4j.sh import
```

导入内容包括：

- 分类树 JSON 节点
- `relations/*.txt` 关系
- `wanfang_abstract_sampled_updated.json` 文献与“引用”关系

脚本采用幂等写入，可重复执行。

## 3. 3LDentalAgents 配置

在 `config.local.yaml` 中补充：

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

## 4. 依赖

知识工具运行需要：

- `neo4j`
- `numpy`
- `openai`

若当前环境还没有 `neo4j`：

```bash
conda activate oral-agent-lg
pip install neo4j
```

## 5. 运行说明

- Graph-RAG 工具默认只在知识解释型、治疗决策型、部分术后机制型问题触发
- 知识工具失败不会拖垮整轮问诊，系统会自动降级
- 前端病情摘要会展示“知识依据卡”
