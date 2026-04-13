from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase

LABEL_FILES = {
    "dicease_revised.json": "口腔疾病",
    "equipment_revised.json": "器械",
    "examination_revised.json": "检查",
    "medicine_revised.json": "药物",
    "department_revised.json": "科室",
    "prevention_revised.json": "预防",
    "treatment.json": "治疗",
    "anatomy.json": "口腔组织",
    "symptom.json": "症状",
}

LITERATURE_LABEL = "文献"
RELATION_RULES = {
    "就诊": ("口腔疾病", "科室", "就诊"),
    "包含组成": ("器械", "器械", "包含组成"),
    "检查使用器械": ("检查", "器械", "使用器械"),
    "治疗使用器械llm": ("治疗", "器械", "使用器械"),
    "治疗使用药物llm": ("治疗", "药物", "使用药物"),
    "治疗疾病llm": ("治疗", "口腔疾病", "治疗"),
    "预防使用器械": ("预防", "器械", "使用器械"),
    "预防使用药物": ("预防", "药物", "使用药物"),
    "预防疾病": ("预防", "口腔疾病", "预防"),
    "疾病表现为症状": ("口腔疾病", "症状", "表现为"),
}


class OralGraphImporter:
    def __init__(self, uri: str, username: str, password: str, database: str):
        self.driver = GraphDatabase.driver(uri, auth=(username, password))
        self.database = database

    def close(self) -> None:
        self.driver.close()

    def run(self, cypher: str, **params) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, **params)
            return [record.data() for record in result]

    def create_constraints(self) -> None:
        for label in LABEL_FILES.values():
            self.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:`{label}`) REQUIRE n.名称 IS UNIQUE")
        self.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:`{LITERATURE_LABEL}`) REQUIRE n.标题 IS UNIQUE")

    def merge_named_node(self, label: str, name: str, properties: dict[str, Any]) -> None:
        self.run(
            f"""
            MERGE (n:`{label}` {{名称: $name}})
            SET n += $properties
            """,
            name=name,
            properties=properties,
        )

    def merge_literature_node(self, title: str, properties: dict[str, Any]) -> None:
        self.run(
            f"""
            MERGE (n:`{LITERATURE_LABEL}` {{标题: $title}})
            SET n += $properties
            """,
            title=title,
            properties=properties,
        )

    def merge_relation(self, head_label: str, head_name: str, relation: str, tail_label: str, tail_name: str) -> None:
        self.run(
            f"""
            MATCH (a:`{head_label}` {{名称: $head_name}})
            MATCH (b:`{tail_label}` {{名称: $tail_name}})
            MERGE (a)-[:`{relation}`]->(b)
            """,
            head_name=head_name,
            tail_name=tail_name,
        )

    def merge_reference(self, head_label: str, head_name: str, title: str) -> None:
        self.run(
            f"""
            MATCH (a:`{head_label}` {{名称: $head_name}})
            MATCH (b:`{LITERATURE_LABEL}` {{标题: $title}})
            MERGE (a)-[:`引用`]->(b)
            """,
            head_name=head_name,
            title=title,
        )


def normalize_value(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def node_properties(name: str, payload: dict[str, Any]) -> dict[str, Any]:
    props = {"名称": name}
    for key, value in payload.items():
        if key == "包含":
            continue
        props[key] = normalize_value(value)
    return props


def import_tree(importer: OralGraphImporter, label: str, subtree: dict[str, Any], parent_name: str | None = None) -> None:
    for name, payload in subtree.items():
        if not isinstance(payload, dict):
            continue
        importer.merge_named_node(label, name, node_properties(name, payload))
        if parent_name:
            importer.merge_relation(label, parent_name, "包含", label, name)
        if isinstance(payload.get("包含"), dict):
            import_tree(importer, label, payload["包含"], parent_name=name)


def import_relation_files(importer: OralGraphImporter, relations_dir: Path) -> None:
    for file in sorted(relations_dir.glob("*.txt")):
        rule = next((value for key, value in RELATION_RULES.items() if key in file.name), None)
        if rule is None:
            continue
        head_label, tail_label, relation_type = rule
        for line in file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) != 2:
                continue
            importer.merge_relation(head_label, parts[0], relation_type, tail_label, parts[1])


def import_literature(importer: OralGraphImporter, literature_path: Path) -> None:
    papers = json.loads(literature_path.read_text(encoding="utf-8"))
    relation_fields = {
        "对齐疾病": "口腔疾病",
        "对齐药物": "药物",
        "对齐器械": "器械",
        "对齐治疗方案": "治疗",
        "对齐预防方案": "预防",
        "对齐检查": "检查",
    }
    for paper in papers:
        title = paper.get("题目", "").strip()
        if not title:
            continue
        props = {
            "标题": title,
            "作者": normalize_value(paper.get("作者", "")),
            "摘要": normalize_value(paper.get("摘要", "")),
            "作者部门": normalize_value(paper.get("作者部门", "")),
            "期刊信息": normalize_value(paper.get("期刊信息", "")),
        }
        importer.merge_literature_node(title, props)
        for field, label in relation_fields.items():
            for entity_name in paper.get(field, []) or []:
                if entity_name:
                    importer.merge_reference(label, entity_name, title)


def main() -> None:
    parser = argparse.ArgumentParser(description="Import OralGraph source files into Neo4j.")
    parser.add_argument("--source-root", type=str, required=True, help="Path to OralGraph/ClassifyTree")
    parser.add_argument("--uri", type=str, required=True)
    parser.add_argument("--username", type=str, required=True)
    parser.add_argument("--password", type=str, required=True)
    parser.add_argument("--database", type=str, default="neo4j")
    parser.add_argument(
        "--literature-path",
        type=str,
        default="",
        help="Optional explicit path to literature json. Defaults to <source-root>/wanfang_abstract_sampled_updated.json",
    )
    args = parser.parse_args()

    source_root = Path(args.source_root).expanduser().resolve()
    literature_path = Path(args.literature_path).expanduser().resolve() if args.literature_path else source_root / "wanfang_abstract_sampled_updated.json"

    importer = OralGraphImporter(args.uri, args.username, args.password, args.database)
    try:
        importer.create_constraints()
        for file_name, label in LABEL_FILES.items():
            data = json.loads((source_root / file_name).read_text(encoding="utf-8"))
            import_tree(importer, label, data)
        import_relation_files(importer, source_root / "relations")
        import_literature(importer, literature_path)
    finally:
        importer.close()


if __name__ == "__main__":
    main()
