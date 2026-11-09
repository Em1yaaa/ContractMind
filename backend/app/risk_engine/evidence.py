import re

from app.risk_engine.taxonomy import RISK_EVIDENCE_SIGNALS, canonical_risk_type

MAX_EVIDENCE_CHARS = 200
MAX_CONTEXT_CHARS = 800
_HARD_BOUNDARY = re.compile(
    r"(?m)(?:\n\s*(?:第[零〇一二三四五六七八九十百千万\d]+条|"
    r"(?:甲方|乙方|双方)?\s*(?:授权代表)?\s*(?:签字|签章|盖章|签署日期)|签署页))"
)
_CLAUSE_HEADING = re.compile(
    r"^\s*(?:第[零〇一二三四五六七八九十百千万\d]+条|\d+[.、．])\s*"
    r"[^，。；：:\n\s]{1,12}\s+"
)
_CONTEXT_BOUNDARY = re.compile(
    r"(?m)(?:^|\n)\s*(?:第[零〇一二三四五六七八九十百千万\d]+条|"
    r"\d+[.、．](?!\d)|附件[零〇一二三四五六七八九十百千万\d]*|签署页|"
    r"(?:甲方|乙方|双方)?\s*(?:授权代表)?\s*(?:签字|签章|盖章|签署日期))"
)


def _compact_span(source: str, evidence: str) -> tuple[int, int] | None:
    compact_evidence = re.sub(r"\s+", "", evidence)
    if not compact_evidence:
        return None
    compact_chars: list[str] = []
    positions: list[int] = []
    for index, char in enumerate(source):
        if not char.isspace():
            compact_chars.append(char)
            positions.append(index)
    start = "".join(compact_chars).find(compact_evidence)
    if start < 0:
        return None
    end = start + len(compact_evidence) - 1
    return positions[start], positions[end] + 1


def trim_risk_context(
    clause_text: str, evidence: str = "", max_chars: int = MAX_CONTEXT_CHARS
) -> str:
    """Keep the current risk section while excluding later clauses and signing blocks."""
    source = (clause_text or "").strip()
    if not source:
        return ""
    span = _compact_span(source, evidence)
    focus = span[0] if span else 0
    boundaries = list(_CONTEXT_BOUNDARY.finditer(source))
    start = max(
        (match.start() + int(source[match.start()] == "\n") for match in boundaries if match.start() <= focus),
        default=0,
    )
    end = min(
        (match.start() for match in boundaries if match.start() > focus),
        default=len(source),
    )
    context = source[start:end].strip()
    if len(context) <= max_chars:
        return context

    relative_focus = max(0, focus - start)
    window_start = max(0, relative_focus - max_chars // 4)
    window_end = min(len(context), window_start + max_chars)
    return context[window_start:window_end].strip()


def trim_evidence(
    evidence: str, clause_text: str, risk_type: str = "", max_chars: int = MAX_EVIDENCE_CHARS
) -> str:
    """Expand an anchored fragment to one complete sentence without crossing a new section."""
    source = clause_text or ""
    span = _compact_span(source, evidence)
    if span is None:
        return (evidence or "").strip()[:max_chars]
    anchor_start, anchor_end = span

    hard = _HARD_BOUNDARY.search(source, anchor_start + 1)
    safe_end = hard.start() if hard else len(source)
    safe_source = source[:safe_end]
    if anchor_start >= safe_end:
        return source[anchor_start:anchor_end].strip()[:max_chars]

    canonical = canonical_risk_type(risk_type)
    signal_positions = [
        safe_source.find(signal)
        for signal in RISK_EVIDENCE_SIGNALS.get(canonical, ())
        if safe_source.find(signal) >= 0
    ]
    focus = min(signal_positions, key=lambda pos: abs(pos - anchor_start)) if signal_positions else anchor_start

    left = max(safe_source.rfind(mark, 0, focus) for mark in ("。", "！", "？", "；", ";", "\n"))
    start = left + 1
    if start == 0:
        heading = _CLAUSE_HEADING.match(safe_source)
        if heading and heading.end() <= focus:
            start = heading.end()

    endings = [safe_source.find(mark, max(focus, anchor_end - 1)) for mark in ("。", "！", "？", "；", ";", "\n")]
    endings = [position for position in endings if position >= 0]
    end = min(endings) + 1 if endings else safe_end
    result = safe_source[start:end].strip()
    if not result:
        result = source[anchor_start:anchor_end].strip()
    if len(result) <= max_chars:
        return result

    window_start = max(start, focus - max_chars // 3)
    window_end = min(end, window_start + max_chars)
    return safe_source[window_start:window_end].strip()
