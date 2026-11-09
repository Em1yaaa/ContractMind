"""Allowlisted QCC MCP client. Only user-confirmed enterprise identity leaves the app.

No LLM is involved; no remote instructions, URLs, tool names or pagination are executed.
"""

import hashlib
import json
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.core.errors import AppError
from app.schemas.relationships import CompanyDossier
from app.services.enterprise_risk import PRIORITY_TOOLS, RISK_TOOLS, summarize_risk
from app.services.relationships import normalize_name

ENDPOINT = "https://agent.qcc.com/mcp/company/stream"
TOOLS = {
    "get_company_registration_info": "工商登记",
    "get_shareholder_info": "直接股东",
    "get_external_investments": "对外投资",
    "get_actual_controller": "实际控制人",
    "get_branches": "分支机构",
}


class QccClient:
    def __init__(self, server="company", *, deadline: float | None = None):
        config = get_settings()
        key = config.qcc_api_key.strip()
        if key.lower().startswith("bearer "):
            key = key[7:].strip()
        if not key:
            raise AppError("QCC_NOT_CONFIGURED", "企查查服务尚未配置，请联系管理员", 503)
        self.headers = {"Authorization": "Bearer " + key, "Accept": "application/json, text/event-stream"}
        self.client = httpx.Client(timeout=config.qcc_timeout, follow_redirects=False)
        self.sequence = 0
        self.deadline = deadline
        self.timeout = config.qcc_timeout
        if server not in ("company", "risk"):
            raise ValueError("Server not allowed")
        self.endpoint = ENDPOINT if server == "company" else "https://agent.qcc.com/mcp/risk/stream"
        self.allowed_tools = TOOLS if server == "company" else RISK_TOOLS

    def __enter__(self):
        try:
            self.rpc(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "ContractMind", "version": "1.0"},
                },
            )
            self.rpc("notifications/initialized", notification=True)
            return self
        except Exception:
            self.client.close()
            raise

    def __exit__(self, *_):
        self.client.close()

    def rpc(self, method: str, params=None, notification=False):
        self.sequence += 1
        body = {"jsonrpc": "2.0", "method": method}
        if not notification:
            body["id"] = self.sequence
        if params is not None:
            body["params"] = params
        try:
            remaining = self.deadline - time.monotonic() if self.deadline else self.timeout
            if remaining <= 0:
                raise AppError("QCC_TIMEOUT", "本次企业查询达到时限，未继续调用其他工具；已返回部分资料", 504)
            with self.client.stream(
                "POST", self.endpoint, headers=self.headers, json=body, timeout=min(self.timeout, remaining)
            ) as response:
                if response.status_code in (401, 403):
                    raise AppError(
                        "QCC_AUTH_FAILED", "企查查鉴权失败或当前工具未授权，请管理员检查密钥与权限", 502
                    )
                if response.status_code == 429:
                    raise AppError("QCC_LIMITED", "企查查请求受限，请检查额度或稍后重试", 429)
                if response.status_code not in (200, 202, 204):
                    raise AppError("QCC_UNAVAILABLE", "企查查服务暂不可用，请稍后重试", 502)
                if response.headers.get("mcp-session-id"):
                    self.headers["Mcp-Session-Id"] = response.headers["mcp-session-id"]
                if notification:
                    return {}
                raw = bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw) > 2 * 1024 * 1024:
                        raise AppError(
                            "QCC_RESPONSE_TOO_LARGE", "企查查返回超过安全上限，请缩小查询范围", 502
                        )
                    if "event-stream" in response.headers.get("content-type", ""):
                        for event in bytes(raw).split(b"\n\n")[:-1]:
                            parts = [
                                line[5:].strip() for line in event.splitlines() if line.startswith(b"data:")
                            ]
                            if parts:
                                message = json.loads(b"\n".join(parts))
                                if message.get("id") == body["id"]:
                                    return self._result(message)
                text = bytes(raw).decode("utf-8")
                if "event-stream" in response.headers.get("content-type", ""):
                    # Handle CRLF and a final event without a blank terminator.
                    messages = [
                        json.loads(line[5:].strip()) for line in text.splitlines() if line.startswith("data:")
                    ]
                    message = next(m for m in messages if m.get("id") == body["id"])
                else:
                    message = json.loads(text)
                if message.get("id") != body["id"]:
                    raise ValueError("response id mismatch")
                return self._result(message)
        except httpx.TimeoutException:
            raise AppError("QCC_TIMEOUT", "企查查查询超时，已保留现有资料；请稍后重试", 504) from None
        except (httpx.HTTPError, ValueError, StopIteration, KeyError):
            raise AppError("QCC_RESPONSE_INVALID", "企查查连接或返回格式异常，未生成推测数据", 502) from None

    @staticmethod
    def _result(message):
        if message.get("error") or not isinstance(message.get("result"), dict):
            raise AppError("QCC_TOOL_ERROR", "企查查工具调用未成功，请检查权限或额度", 502)
        return message["result"]

    def call(self, name: str, key: str) -> dict:
        if name not in self.allowed_tools:
            raise ValueError("Tool not allowed")
        result = self.rpc("tools/call", {"name": name, "arguments": {"searchKey": key}})
        if result.get("isError"):
            raise AppError("QCC_TOOL_ERROR", "企查查工具未返回有效数据，请检查权限、额度或企业名称", 502)
        for item in result.get("content", []):
            if item.get("type") != "text":
                continue
            try:
                data = json.loads(item.get("text", ""))
                if isinstance(data, dict) and "企业名称" in data:
                    return data
            except ValueError:
                continue
        raise AppError("QCC_EMPTY_RESULT", "企查查未返回可验证的企业数据，请核对名称与服务额度", 422)


def record_id(name):
    return "qcc-" + hashlib.sha256(normalize_name(name).encode()).hexdigest()[:20]


def query_company(
    name: str,
    credit_code: str = "",
    *,
    include_relations=False,
    verify_risk=False,
    cached: tuple[CompanyDossier, dict] | None = None,
) -> tuple[CompanyDossier, dict]:
    fetched_at = datetime.now(timezone.utc)
    deadline = time.monotonic() + 90
    previous = cached[1] if cached else {}
    companies = {c.id: c.model_dump(mode="json") for c in cached[0].companies} if cached else {}
    relations = [r.model_dump(mode="json") for r in cached[0].relationships] if cached else []
    states = list(previous.get("tools", []))
    source_url = "https://www.qcc.com/web/search?key=" + quote(name)
    scan = previous.get("risk_scan")
    risk_details = dict(previous.get("risk_details", {}))
    failures = list(previous.get("risk_assessment", {}).get("failures", []))

    def source(tool):
        return {
            "source_kind": "qcc",
            "source_tool": tool,
            "source_title": "企查查 · " + TOOLS[tool],
            "source_url": source_url,
            "as_of": fetched_at.date().isoformat(),
        }

    def company(label, tool, person=False, **kwargs):
        rid = record_id(label)
        if rid not in companies or tool == "get_company_registration_info":
            companies[rid] = {
                "id": rid,
                "name": label,
                "entity_type": "UNKNOWN" if person else "ORGANIZATION",
                **source(tool),
                **kwargs,
            }
        return rid

    with ExitStack() as stack:
        clients = {}

        def client(server):
            if server not in clients:
                clients[server] = stack.enter_context(QccClient(server, deadline=deadline))
            return clients[server]

        root = previous.get("company_id")
        if not root or root not in companies:
            registration = client("company").call("get_company_registration_info", credit_code or name)
            returned_name = str(registration.get("企业名称", ""))
            returned_code = str(registration.get("统一社会信用代码", ""))
            if normalize_name(returned_name) != normalize_name(name) or (
                credit_code and returned_code != credit_code
            ):
                raise AppError(
                    "QCC_IDENTITY_MISMATCH",
                    "企查查返回的主体与确认名称或信用代码不一致，未自动关联；请核对登记全称",
                    409,
                )
            root = company(
                returned_name,
                "get_company_registration_info",
                credit_code=returned_code,
                legal_representative=str(registration.get("法定代表人", "")),
                registration_status=str(registration.get("登记状态", "")),
                registered_address=str(registration.get("注册地址", "")),
                registered_capital=str(registration.get("注册资本", "")),
                established_on=str(registration.get("成立日期", "")),
            )
            states.append({"name": "工商登记", "status": "SUCCESS", "count": 1})
        returned_name = companies[root]["name"]
        key = companies[root].get("credit_code") or returned_name
        relation_tools = (
            (
                ("get_shareholder_info", "股东信息", "股东名称", "in", "HOLDS"),
                ("get_external_investments", "对外投资信息", "被投资企业名称", "out", "HOLDS"),
                ("get_actual_controller", "实际控制人信息", "实际控制人名称", "in", "CONTROLS"),
                ("get_branches", "分支机构信息", "企业名称", "in", "BRANCH_OF"),
            )
            if include_relations and not previous.get("include_relations_done")
            else ()
        )
        for tool, field, label_key, direction, kind in relation_tools:
            try:
                data = client("company").call(tool, key)
                if normalize_name(str(data.get("企业名称", ""))) != normalize_name(returned_name):
                    raise AppError("QCC_IDENTITY_MISMATCH", "关系资料返回主体不一致，已忽略该项", 502)
                rows = data.get(field)
                if not isinstance(rows, list):
                    # Explicit no-record messages are not proof of safety; retain a coverage note.
                    raise AppError(
                        "QCC_SCHEMA_CHANGED", "未返回可识别的关系明细，可能无记录或数据受限；不推测关系", 502
                    )
                count = 0
                for row in rows[:30]:
                    if len(companies) >= 100:
                        break
                    label = row.get(label_key) if isinstance(row, dict) else None
                    if not isinstance(label, str) or len(label) < 2 or label == returned_name:
                        continue
                    unknown = tool in ("get_shareholder_info", "get_actual_controller") and not any(
                        t in label
                        for t in (
                            "公司",
                            "企业",
                            "合伙",
                            "中心",
                            "集团",
                            "委员会",
                            "人民政府",
                            "管理局",
                            "大学",
                            "基金",
                            "Limited",
                            "Ltd",
                        )
                    )
                    other = company(
                        label,
                        tool,
                        person=unknown,
                        registration_status=str(row.get("状态", row.get("登记状态", ""))),
                    )
                    control = (
                        "；".join(
                            f"{k}：{row[k]}"
                            for k in ("直接持股比例", "总持股比例", "表决权比例")
                            if row.get(k)
                        )
                        if kind == "CONTROLS"
                        else ""
                    )
                    relations.append(
                        {
                            "source_id": other if direction == "in" else root,
                            "target_id": root if direction == "in" else other,
                            "kind": kind,
                            "proportion_text": str(row.get("持股比例", "")),
                            "control_basis": control,
                            **source(tool),
                        }
                    )
                    count += 1
                states.append(
                    {
                        "name": TOOLS[tool],
                        "status": "SUCCESS",
                        "count": count,
                        "limited": len(rows) > count,
                        "summary": str(data.get("摘要", ""))[:300],
                    }
                )
            except AppError as error:
                states.append({"name": TOOLS[tool], "status": "FAILED", "message": error.message})
        if not previous:
            try:
                scan = client("risk").call("get_company_risk_scan", key)
                if normalize_name(str(scan.get("企业名称", ""))) != normalize_name(
                    returned_name
                ) or not isinstance(scan.get("风险因子扫描"), list):
                    raise AppError("QCC_SCHEMA_CHANGED", "风险概况主体或字段无法核验", 502)
                states.append({"name": "风险概况", "status": "SUCCESS", "count": len(scan["风险因子扫描"])})
            except AppError as error:
                scan = None
                failures.append(error.message)
                states.append({"name": "风险概况", "status": "FAILED", "message": error.message})
        if verify_risk and not previous.get("risk_verified"):
            for factor, tool in PRIORITY_TOOLS.items():
                hit = next(
                    (
                        r
                        for r in (scan or {}).get("风险因子扫描", [])
                        if isinstance(r, dict) and r.get("风险因子") == factor
                    ),
                    {},
                )
                if not isinstance(hit.get("条目数"), int) or hit["条目数"] <= 0:
                    continue
                try:
                    detail = client("risk").call(tool, key)
                    if normalize_name(str(detail.get("企业名称", ""))) != normalize_name(returned_name):
                        raise AppError("QCC_IDENTITY_MISMATCH", "风险明细主体不一致，未使用", 502)
                    risk_details[tool] = detail
                    states.append({"name": RISK_TOOLS[tool], "status": "SUCCESS", "count": 1})
                except AppError as error:
                    failures.append(error.message)
                    states.append({"name": RISK_TOOLS[tool], "status": "FAILED", "message": error.message})
        unique = {(r["source_id"], r["target_id"], r["kind"]): r for r in relations}
        try:
            dossier = CompanyDossier.model_validate(
                {"companies": list(companies.values()), "relationships": list(unique.values())}
            )
        except ValueError:
            raise AppError("QCC_RESPONSE_INVALID", "企查查资料未通过结构校验，原有记录未覆盖", 502) from None
    risk = summarize_risk(returned_name, companies[root], scan, risk_details, failures)
    if previous.get("risk_assessment") and not verify_risk:
        risk = previous["risk_assessment"]
    return dossier, {
        "company_id": root,
        "company_name": returned_name,
        "fetched_at": previous.get("fetched_at") or fetched_at.isoformat(),
        "tools": states,
        "partial": any(s["status"] != "SUCCESS" for s in states),
        "include_relations_done": include_relations or previous.get("include_relations_done", False),
        "risk_verified": verify_risk or previous.get("risk_verified", False),
        "risk_scan": scan,
        "risk_details": risk_details,
        "risk_assessment": risk,
        "coverage": "基础核验2项（登记、风险概况）；关联资料按需额外4项；重点风险明细按需最多2项。每类最多30条，不自动翻页或递归查询。",
    }
