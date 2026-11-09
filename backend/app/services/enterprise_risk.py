"""Explainable review-priority labels, not a credit rating or legal conclusion."""

from datetime import datetime, timezone

from app.services.relationships import normalize_name

RISK_TOOLS = {
    "get_company_risk_scan": "企业风险概况",
    "get_dishonest_info": "失信信息明细",
    "get_serious_violation": "严重违法明细",
}
PRIORITY_TOOLS = {"失信信息": "get_dishonest_info", "严重违法": "get_serious_violation"}


def summarize_risk(
    name: str, registration: dict, scan: dict | None, details: dict, failures: list[str]
) -> dict:
    factors = []
    if scan and normalize_name(str(scan.get("企业名称", ""))) == normalize_name(name):
        for row in scan.get("风险因子扫描", [])[:35]:
            if not isinstance(row, dict):
                continue
            count, factor = row.get("条目数"), row.get("风险因子")
            if (
                isinstance(count, int)
                and not isinstance(count, bool)
                and count >= 0
                and isinstance(factor, str)
            ):
                factors.append({"name": factor[:80], "count": count})
    evidence = []
    status = registration.get("registration_status", "")
    if status in ("注销", "已注销", "吊销", "已吊销", "吊销，未注销", "吊销,未注销", "吊销未注销"):
        evidence.append(
            {
                "title": "登记状态需重点核验",
                "detail": f"企查查登记状态：{status}。签约前核对主体资格与责任承接安排。",
                "tool": "get_company_registration_info",
                "level": "HIGH",
            }
        )
    for tool in PRIORITY_TOOLS.values():
        payload = details.get(tool)
        if not isinstance(payload, dict) or normalize_name(
            str(payload.get("企业名称", ""))
        ) != normalize_name(name):
            continue
        rows = [
            row
            for value in payload.values()
            if isinstance(value, list)
            for row in value[:10]
            if isinstance(row, dict)
        ]
        for row in rows:
            if any(
                row.get(k) and normalize_name(str(row[k])) != normalize_name(name)
                for k in ("被执行人名称", "失信被执行人名称", "企业名称")
            ):
                continue
            # Removed/withdrawn/repaired historical entries cannot produce a current red flag.
            if any(row.get(k) not in (None, "", "-", "--") for k in ("移出日期", "移除日期", "退出日期")):
                continue
            if any(word in str(row.get("状态", "")) for word in ("移出", "撤销", "已履行", "已修复", "失效")):
                continue
            recognized = (
                any(row.get(k) for k in ("执行法院", "执行依据文号", "失信被执行人行为具体情形"))
                if tool == "get_dishonest_info"
                else bool(
                    row.get("列入原因")
                    and any(row.get(k) for k in ("列入日期", "列入时间", "决定机关", "作出决定机关"))
                )
            )
            if not recognized:
                continue
            allowed = (
                "案号",
                "执行法院",
                "执行依据文号",
                "立案日期",
                "发布日期",
                "失信被执行人行为具体情形",
                "列入原因",
                "列入日期",
                "列入时间",
                "决定机关",
                "作出决定机关",
                "状态",
            )
            fact = "；".join(f"{k}：{str(row[k])[:250]}" for k in allowed if row.get(k))[:1200]
            evidence.append({"title": RISK_TOOLS[tool], "detail": fact, "tool": tool, "level": "HIGH"})
            if sum(e["tool"] == tool for e in evidence) >= 3:
                break
    if evidence:
        level, label = "HIGH", "高风险关注"
    elif any(f["count"] for f in factors):
        level, label = "REVIEW", "有记录·待核验"
    elif len({factor["name"] for factor in factors}) == 35 and not failures:
        level, label = "NO_SIGNALS", "已查维度未见记录"
    else:
        level, label = "UNKNOWN", "资料不足·待核验"
    return {
        "level": level,
        "label": label,
        "factors": factors,
        "evidence": evidence,
        "failures": failures,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "method_version": "enterprise-review-priority-v1",
        "scope": "企业当前结构化风险信息辅助筛查；未覆盖新闻舆情或完整尽调，不是信用评级，不作自动准入决定。",
        "rule": "登记状态为注销/吊销，或当前失信/严重违法明细可验证时标红；仅有计数、诉讼或关联关系不直接标红。",
    }
