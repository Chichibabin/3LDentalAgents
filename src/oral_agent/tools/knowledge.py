from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from openai import OpenAI
try:
    from neo4j import GraphDatabase
except Exception:  # pragma: no cover - dependency may be absent before deployment
    GraphDatabase = None

from oral_agent.config import Settings
from oral_agent.llm import extract_json_object
from oral_agent.state import KnowledgeEntity, KnowledgeRelation, KnowledgeToolResult


LABEL_MAP = {
    "口腔疾病": "口腔疾病",
    "器械": "器械",
    "文献": "文献",
    "检查": "检查",
    "治疗": "治疗",
    "科室": "科室",
    "药物": "药物",
    "预防": "预防",
    "口腔组织": "口腔组织",
    "症状": "症状",
}


class KnowledgeToolError(RuntimeError):
    """Raised when the knowledge tool cannot initialize or query its stores."""


class EntityVectorIndex:
    def __init__(self, npz_path: str):
        configured_path = Path(npz_path).expanduser()
        path = configured_path.resolve()
        if not path.exists():
            bundled_path = Path(__file__).resolve().parent / "data" / configured_path.name
            if bundled_path.exists():
                path = bundled_path
        if not path.exists():
            raise KnowledgeToolError(f"entity_vector_missing:{path}")
        data = np.load(path)
        self.ids = data["node_ids"]
        self.labels = data["node_labels"]
        embeddings = data["embeddings"].astype("float32")
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        self.embeddings = embeddings / np.clip(norms, 1e-8, None)

    def query(self, vector: np.ndarray, label: str | None = None, top_k: int = 5) -> list[KnowledgeEntity]:
        mask = np.ones(len(self.ids), dtype=bool)
        if label:
            mask = self.labels == label
        if not np.any(mask):
            return []
        subset_vectors = self.embeddings[mask]
        scores = subset_vectors @ vector
        top_indices = np.argsort(scores)[::-1][:top_k]
        source_indices = np.where(mask)[0][top_indices]
        return [
            {
                "name": str(self.ids[index]),
                "label": str(self.labels[index]),
                "score": float(scores[top_indices[position]]),
                "match_type": "vector",
            }
            for position, index in enumerate(source_indices)
        ]


class Neo4jKnowledgeClient:
    def __init__(self, uri: str, username: str, password: str, database: str = "neo4j"):
        if GraphDatabase is None:
            raise KnowledgeToolError("neo4j_driver_missing")
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self.database = database

    def run(self, cypher: str, **params) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, **params)
            return [record.data() for record in result]

    def search_entity(self, mention: str, label: str | None = None, top_k: int = 3) -> list[dict[str, Any]]:
        return self.run(
            """
            MATCH (n)
            WHERE ($label = '' OR $label IN labels(n))
              AND (
                toLower(coalesce(n.名称, '')) CONTAINS toLower($mention)
                OR toLower(coalesce(n.标题, '')) CONTAINS toLower($mention)
              )
            RETURN labels(n) AS labels, properties(n) AS properties
            LIMIT $top_k
            """,
            mention=mention,
            label=label or "",
            top_k=top_k,
        )

    def get_entity(self, name: str) -> dict[str, Any] | None:
        rows = self.run(
            """
            MATCH (n)
            WHERE n.名称 = $name OR n.标题 = $name
            RETURN labels(n) AS labels, properties(n) AS properties
            LIMIT 1
            """,
            name=name,
        )
        return rows[0] if rows else None

    def get_related_entity(self, seed_name: str, relation: str, direction: str = "out") -> str | None:
        if direction == "out":
            cypher = (
                f"MATCH (a)-[:`{relation}`]->(b) "
                "WHERE a.名称 = $seed OR a.标题 = $seed "
                "RETURN coalesce(b.名称, b.标题) AS name LIMIT 1"
            )
        else:
            cypher = (
                f"MATCH (b)-[:`{relation}`]->(a) "
                "WHERE a.名称 = $seed OR a.标题 = $seed "
                "RETURN coalesce(b.名称, b.标题) AS name LIMIT 1"
            )
        rows = self.run(cypher, seed=seed_name)
        return rows[0]["name"] if rows else None

    def get_relation_path(self, head_name: str, relation: str, tail_name: str) -> dict[str, Any] | None:
        rows = self.run(
            f"""
            MATCH (a)-[:`{relation}`]->(b)
            WHERE (a.名称 = $head OR a.标题 = $head)
              AND (b.名称 = $tail OR b.标题 = $tail)
            RETURN coalesce(a.名称, a.标题) AS head,
                   '{relation}' AS relation,
                   coalesce(b.名称, b.标题) AS tail,
                   labels(a) AS head_labels,
                   labels(b) AS tail_labels
            LIMIT 1
            """,
            head=head_name,
            tail=tail_name,
        )
        return rows[0] if rows else None

    def close(self) -> None:
        self.driver.close()


class OralKnowledgeTool:
    TOOL_NAME = "retrieve_oral_knowledge"
    TOOL_VERSION = "1.0"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.chat_client = OpenAI(api_key=settings.llm.api_key, base_url=settings.llm.base_url)
        self.embedding_client = OpenAI(api_key=settings.llm.api_key, base_url=settings.llm.base_url)
        self.vector_index = EntityVectorIndex(settings.knowledge_tool.entity_vector_path)
        self.neo4j = Neo4jKnowledgeClient(
            settings.neo4j.uri,
            settings.neo4j.username,
            settings.neo4j.password,
            settings.neo4j.database,
        )

    def retrieve_oral_knowledge(
        self,
        query: str,
        *,
        intent: str = "",
        conversation: str = "",
    ) -> KnowledgeToolResult:
        entities = self._extract_entities(query, conversation, intent)
        query_graph = self._extract_relations(query, entities)
        resolved = self._resolve_query_graph(query_graph)
        evidence_nodes, evidence_paths = self._collect_evidence(resolved)
        summary_payload = self._summarize(query, intent, resolved["entities"], resolved["relations"], evidence_nodes, evidence_paths)
        return {
            "tool_name": self.TOOL_NAME,
            "tool_version": self.TOOL_VERSION,
            "status": "ok",
            "knowledge_summary": summary_payload.get("knowledge_summary", "已完成知识检索。"),
            "resolved_entities": resolved["entities"],
            "resolved_relations": resolved["relations"],
            "evidence_nodes": evidence_nodes,
            "evidence_paths": evidence_paths,
            "limitations": summary_payload.get("limitations", ["知识图谱检索仅作为辅助依据，仍需结合问诊与临床检查判断。"]),
            "confidence": summary_payload.get("confidence", "medium"),
            "raw_response": summary_payload.get("raw_response", ""),
        }

    def _extract_entities(self, query: str, conversation: str, intent: str) -> list[dict[str, str]]:
        prompt = f"""
你是口腔医学知识图谱实体抽取助手。请根据用户问题抽取最可能参与知识检索的实体。

只从以下类型中选择：口腔疾病、器械、文献、检查、治疗、科室、药物、预防、症状。
若用户没有明确说出实体名称，但给了足够描述，可将 name 写成 "?"，把识别线索放进 description。
不要抽取过多实体，通常 2-5 个即可。
只输出 JSON 对象。

当前问诊路径：{intent}
对话上下文：
{conversation}

当前问题：
{query}

输出格式：
{{
  "entities": [
    {{"name":"","type":"","description":""}}
  ]
}}
"""
        content = self._chat_completion(prompt, self.settings.knowledge_tool.chat_model)
        parsed = extract_json_object(content)
        if isinstance(parsed, dict):
            return parsed.get("entities", [])
        return []

    def _extract_relations(self, query: str, entities: list[dict[str, str]]) -> dict[str, Any]:
        entities_with_id = []
        for index, entity in enumerate(entities):
            payload = dict(entity)
            payload["id"] = index
            entities_with_id.append(payload)
        prompt = f"""
你是口腔医学知识图谱关系抽取助手。请根据问题和实体，抽取实体之间可能存在的语义关系。

允许关系仅限：使用器械、使用药物、就诊、治疗、预防、引用、表现为。
只在能从问题语义判断两者确实有关时才输出关系。
只输出 JSON 对象。

问题：
{query}

实体：
{json.dumps(entities_with_id, ensure_ascii=False)}

输出格式：
{{
  "relations": [
    {{"head":"0","relation":"治疗","tail":"1"}}
  ]
}}
"""
        content = self._chat_completion(prompt, self.settings.knowledge_tool.chat_model)
        parsed = extract_json_object(content)
        relations_raw = parsed.get("relations", []) if isinstance(parsed, dict) else []
        relations: list[KnowledgeRelation] = []
        for relation in relations_raw:
            try:
                relations.append(
                    {
                        "head": str(relation["head"]),
                        "relation": str(relation["relation"]),
                        "tail": str(relation["tail"]),
                    }
                )
            except KeyError:
                continue
        return {"entities": entities_with_id, "relations": relations}

    def _resolve_query_graph(self, query_graph: dict[str, Any]) -> dict[str, list]:
        entities = query_graph.get("entities", [])
        relations = query_graph.get("relations", [])
        resolved_entities: list[KnowledgeEntity] = []
        names_by_id: dict[str, str] = {}

        for entity in entities:
            entity_type = LABEL_MAP.get(entity.get("type", ""), entity.get("type", ""))
            explicit_name = (entity.get("name") or "").strip()
            description = (entity.get("description") or "").strip()
            if explicit_name and explicit_name != "?":
                matched = self.neo4j.search_entity(explicit_name, entity_type, top_k=1)
                if matched:
                    record = matched[0]
                    name = record["properties"].get("名称") or record["properties"].get("标题") or explicit_name
                    resolved_entities.append(
                        {
                            "name": name,
                            "label": record["labels"][0] if record["labels"] else entity_type,
                            "score": 1.0,
                            "match_type": "exact",
                        }
                    )
                    names_by_id[str(entity["id"])] = name
                    continue
            query_text = description or explicit_name
            if not query_text:
                continue
            candidates = self._vector_search(query_text, entity_type, top_k=1)
            if candidates:
                resolved_entities.append(candidates[0])
                names_by_id[str(entity["id"])] = candidates[0]["name"]

        resolved_relations: list[KnowledgeRelation] = []
        for relation in relations:
            head_id = str(relation["head"])
            tail_id = str(relation["tail"])
            head_name = names_by_id.get(head_id, "")
            tail_name = names_by_id.get(tail_id, "")
            relation_name = relation["relation"]
            if head_name and not tail_name:
                found = self.neo4j.get_related_entity(head_name, relation_name, "out")
                if found:
                    tail_name = found
                    names_by_id[tail_id] = found
            elif tail_name and not head_name:
                found = self.neo4j.get_related_entity(tail_name, relation_name, "in")
                if found:
                    head_name = found
                    names_by_id[head_id] = found
            if head_name and tail_name:
                resolved_relations.append({"head": head_name, "relation": relation_name, "tail": tail_name})

        for entity_id, entity_name in names_by_id.items():
            if entity_name not in {item["name"] for item in resolved_entities}:
                node = self.neo4j.get_entity(entity_name)
                if node:
                    resolved_entities.append(
                        {
                            "name": entity_name,
                            "label": node["labels"][0] if node["labels"] else "",
                            "score": 0.8,
                            "match_type": "graph_resolved",
                        }
                    )
        return {"entities": resolved_entities, "relations": resolved_relations}

    def _collect_evidence(
        self,
        resolved: dict[str, list],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        evidence_nodes: list[dict[str, Any]] = []
        seen = set()
        for entity in resolved["entities"]:
            if entity["name"] in seen:
                continue
            node = self.neo4j.get_entity(entity["name"])
            if node:
                evidence_nodes.append(
                    {
                        "name": entity["name"],
                        "labels": node["labels"],
                        "properties": node["properties"],
                    }
                )
                seen.add(entity["name"])
        evidence_paths: list[dict[str, Any]] = []
        for relation in resolved["relations"]:
            path = self.neo4j.get_relation_path(relation["head"], relation["relation"], relation["tail"])
            if path:
                evidence_paths.append(path)
        return evidence_nodes[:6], evidence_paths[:6]

    def _summarize(
        self,
        query: str,
        intent: str,
        entities: list[KnowledgeEntity],
        relations: list[KnowledgeRelation],
        evidence_nodes: list[dict[str, Any]],
        evidence_paths: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if not evidence_nodes and not evidence_paths:
            return {
                "knowledge_summary": "本轮没有从专科知识图谱中检索到足够直接的依据，后续回答将主要基于问诊信息与通用分诊规则。",
                "limitations": ["当前问题与图谱中的实体或关系匹配有限，不能把未命中视为否定结论。"],
                "confidence": "low",
                "raw_response": "",
            }
        prompt = f"""
你是口腔专科知识整理助手。请基于给定的图谱检索结果，生成适合问诊系统消费的简洁知识摘要。
不要做超出证据的推断，不要输出思维链，只输出 JSON。

当前问诊路径：{intent}
用户问题：{query}
命中实体：{json.dumps(entities, ensure_ascii=False)}
命中关系：{json.dumps(relations, ensure_ascii=False)}
证据节点：{json.dumps(evidence_nodes, ensure_ascii=False)}
证据路径：{json.dumps(evidence_paths, ensure_ascii=False)}

输出格式：
{{
  "knowledge_summary": "",
  "limitations": [""],
  "confidence": "low|medium|high"
}}
"""
        content = self._chat_completion(prompt, self.settings.knowledge_tool.chat_model)
        parsed = extract_json_object(content)
        if isinstance(parsed, dict):
            parsed["raw_response"] = content
            return parsed
        return {
            "knowledge_summary": "已命中相关专科知识证据，可作为本轮回复的辅助依据。",
            "limitations": ["知识摘要结构化失败，建议结合调试信息查看原始结果。"],
            "confidence": "medium",
            "raw_response": content,
        }

    def _vector_search(self, text: str, label: str | None, top_k: int) -> list[KnowledgeEntity]:
        embedding = self.embedding_client.embeddings.create(
            model=self.settings.knowledge_tool.embedding_model,
            input=[text],
        )
        vector = np.array(embedding.data[0].embedding, dtype="float32")
        vector = vector / np.clip(np.linalg.norm(vector), 1e-8, None)
        return self.vector_index.query(vector, label=label, top_k=top_k)

    def _chat_completion(self, prompt: str, model: str) -> str:
        response = self.chat_client.chat.completions.create(
            model=model,
            temperature=0,
            messages=[
                {"role": "system", "content": "你只负责结构化抽取与知识整理。"},
                {"role": "user", "content": prompt},
            ],
            extra_body={"enable_thinking": False},
        )
        return response.choices[0].message.content or "{}"
