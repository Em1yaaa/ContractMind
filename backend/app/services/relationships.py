"""Bounded, deterministic, on-demand relationship analysis; never changes review scores.

Contract evidence and imported company records remain distinct. No model or external
registry is called and company/seal names never establish a control relationship.
"""

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError
from app.schemas.relationships import CompanyDossier

METHOD_URL = "https://www.sac.net.cn/flfg/zlgz/202307/t20230703_60669.html"
RELATION_LABELS = {
    "PARENT_OF": "母子公司",
    "HOLDS": "直接持股",
    "CONTROLS": "控制",
    "GUARANTEES": "担保",
    "BRANCH_OF": "分支机构",
}
COMPANY_RE = re.compile(
    r"[\u4e00-\u9fffA-Za-z0-9（）()·]{2,70}?(?:股份有限公司|有限责任公司|有限公司|集团公司|研究院|医院|大学)"
)
PARTY_RE = re.compile(
    r"(?:甲|乙|丙|丁|戊)方(?:[一二三四五])?(?:[（(][^）)\n]{1,30}[）)])?\s*[:：]\s*([^\n；;]{4,180})"
)


def normalize_name(value: str) -> str:
    return re.sub(r"\s+", "", value).replace("（", "(").replace("）", ")")


def _directory(contract_id: int, version: int) -> Path:
    return get_settings().storage_root / "relationships" / str(contract_id) / str(version)


def read_dossier(contract_id: int, version: int) -> tuple[CompanyDossier, dict]:
    path = _directory(contract_id, version) / "current.json"
    if not path.exists():
        return CompanyDossier(), {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return CompanyDossier.model_validate(data["data"]), data["audit"]
    except (ValueError, KeyError, OSError):
        raise AppError("RELATION_DATA_INVALID", "企业关系资料无法读取，请联系管理员重新导入", 503) from None


def save_dossier(
    contract_id: int, version: int, payload: CompanyDossier, user_id: int, lookups: list | None = None
) -> dict:
    folder = _directory(contract_id, version)
    folder.mkdir(parents=True, exist_ok=True)
    audit = {
        "imported_by": user_id,
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "revision": uuid.uuid4().hex,
        "lookups": lookups or [],
    }
    content = json.dumps({"data": payload.model_dump(mode="json"), "audit": audit}, ensure_ascii=False)
    # Keep immutable imports for traceability, and atomically replace the current pointer.
    (folder / f"{audit['revision']}.json").write_text(content, encoding="utf-8")
    temp = folder / f"{audit['revision']}.tmp"
    temp.write_text(content, encoding="utf-8")
    temp.replace(folder / "current.json")
    return audit


def _evidence(text: str, page: int | None = None, clause: str = "", bbox=None) -> dict:
    return {"quote": text[:600], "page_number": page, "clause_number": clause, "bbox": bbox}


def candidates(result: dict) -> list[dict]:
    pages = result.get("pages", [])
    by_name: dict[str, dict] = {}

    def add(name, role, evidence, origin):
        key = normalize_name(name)
        if len(key) < 4 or any(x in key for x in ("某某", "****", "××", "XXXX")):
            return
        if key not in by_name:
            if len(by_name) >= 30:
                return
            by_name[key] = {
                "id": "party-" + hashlib.sha256(key.encode()).hexdigest()[:12],
                "name": name,
                "roles": [],
                "origins": [],
                "evidence": [],
            }
        item = by_name[key]
        if role not in item["roles"]:
            item["roles"].append(role)
        if origin not in item["origins"]:
            item["origins"].append(origin)
        if evidence not in item["evidence"] and len(item["evidence"]) < 5:
            item["evidence"].append(evidence)

    for element in result.get("elements", []):
        if not element.get("key", "").startswith("party"):
            continue
        value = element.get("value") or ""
        for match in COMPANY_RE.finditer(value):
            name = match.group()
            page = next((p for p in pages if name in (p.get("normalized_text") or "")), None)
            # A model-generated value not found in page text is not source evidence.
            if page:
                source = element.get("source_text") or name
                if source not in page["normalized_text"]:
                    source = name
                add(
                    name, element.get("label", "合同主体"), _evidence(source, page["page_number"]), "合同要素"
                )
    for page in pages:
        text = (page.get("normalized_text") or "")[:200000]
        for party in PARTY_RE.finditer(text):
            match = COMPANY_RE.search(party.group(1))
            if match:
                add(
                    match.group(),
                    party.group().split("：")[0].split(":")[0],
                    _evidence(party.group(), page["page_number"]),
                    "合同原文",
                )
    for finding in result.get("visual_findings", []):
        name = finding.get("related_party") or ""
        if (
            finding.get("finding_type") != "SEAL"
            or finding.get("status") == "MISSING"
            or not COMPANY_RE.fullmatch(name)
        ):
            continue
        # Related-party recognition is only a candidate, not seal authentication or OCR proof.
        add(
            name,
            "印章关联候选",
            _evidence("", finding.get("page_number"), bbox=finding.get("bbox")),
            "视觉候选（待核验）",
        )
    return list(by_name.values())


def cross_clause_findings(clauses: list[dict]) -> list[dict]:
    rules = [
        (
            "payment_acceptance",
            "付款与验收顺序需联审",
            r"(?:验收前[^。；\n]{0,25}(?:全款|全部|100%)|(?:签订|签署)[^。；\n]{0,30}(?:全款|全部价款|100%))",
            r"验收[^。；\n]{0,45}(?:合格|异议|标准|日|工作日)",
            "一处约定提前支付全部价款，另一处约定验收条件，需核对付款是否早于可验证的履约结果。",
            "结合条款适用范围核对付款节点、验收完成条件和不合格救济，不自动推定违约。",
        ),
        (
            "liability_scope",
            "责任上限与例外范围需联审",
            r"(?:无限责任|无限连带|不设上限|责任不受[^。；\n]{0,12}限制)",
            r"(?:赔偿|责任)[^。；\n]{0,30}(?:上限|不超过|限于)",
            "不同条款同时出现不限额责任与限额表述，可能涉及适用主体、事项或例外范围的差异。",
            "逐项明确适用主体、一般责任上限和例外条款，核对是否存在冲突；不能仅凭关键词认定冲突。",
        ),
        (
            "dispute_path",
            "争议解决路径需联审",
            r"(?:提交|提请|申请|由)[^。；\n]{0,30}仲裁(?:委员会|机构|解决)?",
            r"(?:向[^。；\n]{0,30}(?:法院|人民法院)[^。；\n]{0,12}(?:起诉|诉讼)|由[^。；\n]{0,25}(?:法院|人民法院)管辖)",
            "不同条款出现仲裁与法院管辖路径，需确认是否分别针对不同争议、保全或执行。",
            "核对争议范围及例外；如属于同一争议再统一解决路径，保全或执行条款不直接视为冲突。",
        ),
        (
            "confidential_disclosure",
            "保密义务与对外披露需联审",
            r"(?:不得|禁止|严禁)[^。；\n]{0,25}(?:披露|公开|泄露)",
            r"(?:有权|可以|允许)[^。；\n]{0,25}(?:公开|发表|披露|发布)",
            "保密义务与公开披露权限分布在不同条款，需要核对信息范围、审批条件及法定例外。",
            "补充对外披露的授权流程与保密例外，避免将经授权公开误判为违反保密义务。",
        ),
    ]
    findings = []
    ordered = clauses[:500]

    def matches(clause, pattern, code, side):
        text = clause.get("clause_text", "")
        match = re.search(pattern, text)
        if not match:
            return False
        # Do not turn an explicit prohibition into an affirmative obligation.
        context = text[max(0, match.start() - 8) : match.end()]
        if code != "confidential_disclosure" or side != "left":
            if re.search(r"不得|不应|无需|无须|禁止|不承担|不负有|不允许|不可", context):
                return False
        return True

    for code, title, left, right, reason, suggestion in rules:
        left_matches = [a for a in ordered if matches(a, left, code, "left")]
        right_matches = [b for b in ordered if matches(b, right, code, "right")]
        pair = next(((a, b) for a in left_matches for b in right_matches if a.get("id") != b.get("id")), None)
        if pair is None:
            continue
        a, b = pair
        evidence = []
        for clause, pattern in ((a, left), (b, right)):
            text = clause["clause_text"]
            match = re.search(pattern, text)
            start = max(0, match.start() - 80)
            evidence.append(
                _evidence(
                    text[start : min(len(text), start + 500)],
                    clause.get("page_start"),
                    clause.get("clause_number", ""),
                    clause.get("bbox"),
                )
            )
        findings.append(
            {
                "id": code,
                "title": title,
                "status": "NEEDS_REVIEW",
                "reason": reason,
                "suggestion": suggestion,
                "clause_ids": [a["id"], b["id"]],
                "evidence": evidence,
            }
        )
    return findings


def build_relationship_analysis(result: dict, dossier: CompanyDossier, audit: dict | None = None) -> dict:
    parties = candidates(result)
    records = {c.id: c.model_dump(mode="json") for c in dossier.companies}
    lookups = (audit or {}).get("lookups", [])
    assessments = {q["company_id"]: q["risk_assessment"] for q in lookups if q.get("risk_assessment")}
    nodes = [{"id": "contract", "label": result["name"], "kind": "contract", "status": "当前版本"}]
    edges, warnings = [], []
    seeds: set[str] = set()
    for party in parties:
        matches = [c for c in dossier.companies if normalize_name(c.name) == normalize_name(party["name"])]
        anchor = next((q for q in (audit or {}).get("lookups", []) if q.get("party_id") == party["id"]), None)
        if anchor and anchor.get("company_id") in records:
            matches = [c for c in dossier.companies if c.id == anchor["company_id"]]
        party["record_id"] = matches[0].id if len(matches) == 1 else None
        party["match_status"] = (
            "NAME_MATCH" if len(matches) == 1 else "AMBIGUOUS" if matches else "UNRESOLVED"
        )
        nodes.append({"id": party["id"], "label": party["name"], "kind": "party", "status": "待核验主体"})
        edges.append({"source": "contract", "target": party["id"], "label": "识别候选", "kind": "EVIDENCE"})
        if len(matches) == 1:
            seeds.add(matches[0].id)
            edges.append(
                {
                    "source": party["id"],
                    "target": "company-" + matches[0].id,
                    "label": "名称匹配·待核验",
                    "kind": "NAME_MATCH",
                }
            )
        elif len(matches) > 1:
            warnings.append(f"{party['name']}存在同名企业记录，未自动合并。请核对统一社会信用代码。")
    # Undirected two-hop display only. No transitive ownership/control inference.
    visible = set(seeds)
    for _ in range(2):
        neighbors = set()
        for relation in dossier.relationships:
            if relation.source_id in visible or relation.target_id in visible:
                neighbors.update((relation.source_id, relation.target_id))
        visible |= neighbors
    selected = [records[k] for k in records if k in visible]
    for record in selected:
        record["risk_assessment"] = assessments.get(record["id"])
        nodes.append(
            {
                "id": "company-" + record["id"],
                "label": record["name"],
                "kind": "company",
                "status": "企查查资料" if record["source_kind"] == "qcc" else "导入资料",
            }
        )
        nodes[-1]["risk_level"] = (record["risk_assessment"] or {}).get("level", "UNKNOWN")
    for party in parties:
        party["risk_assessment"] = assessments.get(party["record_id"])
        node = next(n for n in nodes if n["id"] == party["id"])
        node["risk_level"] = (party["risk_assessment"] or {}).get("level", "UNKNOWN")
    relations = [
        r.model_dump(mode="json")
        for r in dossier.relationships
        if r.source_id in visible and r.target_id in visible
    ]
    for relation in relations:
        edges.append(
            {
                "source": "company-" + relation["source_id"],
                "target": "company-" + relation["target_id"],
                "label": RELATION_LABELS[relation["kind"]],
                "kind": relation["kind"],
            }
        )
    # Show a matched contract party once rather than two identically named nodes.
    aliases = {"company-" + p["record_id"]: p["id"] for p in parties if p["record_id"]}
    nodes = [node for node in nodes if node["id"] not in aliases]
    edges = [
        {
            **edge,
            "source": aliases.get(edge["source"], edge["source"]),
            "target": aliases.get(edge["target"], edge["target"]),
        }
        for edge in edges
    ]
    edges = [edge for edge in edges if edge["source"] != edge["target"]]
    # Parsed clauses are the only source for cross-clause reasoning. No generated quote is trusted.
    clauses = result.get("clauses", [])
    findings = cross_clause_findings(clauses)
    used_clauses = {cid for f in findings for cid in f["clause_ids"]}
    clause_nodes, clause_edges = [], []
    for clause in clauses:
        if clause["id"] in used_clauses:
            clause_nodes.append(
                {
                    "id": f"clause-{clause['id']}",
                    "kind": "clause",
                    "label": clause["clause_number"] + " " + clause.get("clause_title", ""),
                    "status": "原文条款",
                }
            )
    for finding in findings:
        clause_nodes.append(
            {"id": finding["id"], "kind": "finding", "label": finding["title"], "status": "待复核线索"}
        )
        clause_edges.extend(
            {"source": f"clause-{cid}", "target": finding["id"], "label": "关联证据", "kind": "EVIDENCE"}
            for cid in finding["clause_ids"]
        )
    return {
        "contract_id": result["id"],
        "review_version": result["review_version"],
        "parties": parties,
        "companies": selected,
        "relationships": relations,
        "findings": findings,
        "entity_graph": {"nodes": nodes, "edges": edges},
        "clause_graph": {"nodes": clause_nodes, "edges": clause_edges},
        "warnings": warnings,
        "audit": {
            **(audit or {}),
            "lookups": [
                {k: v for k, v in q.items() if k not in ("risk_scan", "risk_details")} for q in lookups
            ],
        },
        "provider": "local_evidence",
        "external_lookup": "CONFIGURED" if get_settings().qcc_api_key else "NOT_CONFIGURED",
        "coverage": {
            "company_records": len(dossier.companies),
            "matched_records": len(seeds),
            "max_hops": 2,
            "analyzed_clauses": min(len(clauses), 500),
            "truncated": len(clauses) > 500,
        },
        "method_reference": METHOD_URL,
        "limitations": [
            "借鉴同一客户识别与关联关系管理方法，不代表证券业务合规认证。",
            "企业关系来自企查查查询快照或标注来源的导入资料；受权限、数据时效和返回条数限制，不保证完整。",
            "直接持股不等同于母子公司或实际控制；分支机构与子公司分别展示，不自行计算穿透持股。",
            "名称匹配与印章关联均为候选，须结合信用代码核验；不鉴定签章真伪。",
            "跨条款结果为确定性规则筛查线索，不是法律定论，不计入现有风险评分。",
        ],
    }
