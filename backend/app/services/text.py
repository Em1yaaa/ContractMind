import re
from dataclasses import dataclass


class TextChunker:
    def __init__(self, size: int = 6000, overlap: int = 300):
        if size <= 0 or not 0 <= overlap < size:
            raise ValueError("Invalid chunk settings")
        self.size, self.overlap = size, overlap

    def split(self, text: str) -> list[str]:
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + self.size, len(text))
            if end < len(text):
                boundary = text.rfind("\n", start + self.size // 2, end)
                if boundary > start + self.overlap:
                    end = boundary
            chunks.append(text[start:end])
            if end == len(text):
                break
            start = end - self.overlap
        return chunks


@dataclass
class Clause:
    clause_number: str
    clause_title: str
    clause_text: str
    page_start: int
    page_end: int
    position_start: int
    position_end: int
    bbox: list[float] | None = None


class ClauseSplitter:
    pattern = re.compile(
        r"(?m)^[ \t]*(第[零〇一二三四五六七八九十百千万\d]+条|\d+(?:\.\d+)+(?=[ \t\u4e00-\u9fff])|\d+[.、．](?!\d)|\d+(?=[ \t])|[一二三四五六七八九十]+、|[（(][一二三四五六七八九十\d]+[）)])[ \t]*"
    )

    def split(self, pages: list) -> list[Clause]:
        text = "\n".join(page.normalized_text for page in pages)
        offsets = []
        position = 0
        for page in pages:
            offsets.append((position, position + len(page.normalized_text), page))
            position += len(page.normalized_text) + 1
        starts = [(m.start(), m.group(1)) for m in self.pattern.finditer(text)]
        if not starts or starts[0][0] != 0:
            starts.insert(0, (0, "前言"))
        clauses = []
        for index, (start, number) in enumerate(starts):
            end = starts[index + 1][0] if index + 1 < len(starts) else len(text)
            content = text[start:end].strip()
            if not content:
                continue
            related = [p for a, b, p in offsets if a < end and b >= start]
            if not related:
                continue
            bbox = next(
                (
                    b.get("bbox")
                    for p in related
                    for b in p.blocks
                    if b["text"].strip() and b["text"].strip() in content
                ),
                None,
            )
            clauses.append(
                Clause(
                    number,
                    content.splitlines()[0][:180],
                    content,
                    related[0].page_number,
                    related[-1].page_number,
                    start,
                    end,
                    bbox,
                )
            )
        return clauses


def locate_evidence(evidence: str, pages: list) -> tuple[int | None, list | None]:
    compact = re.sub(r"\s+", "", evidence)
    if not compact:
        return None, None
    for page in pages:
        for block in page.blocks:
            candidate = re.sub(r"\s+", "", block["text"])
            if compact in candidate or (len(candidate) > 6 and candidate in compact):
                return page.page_number, block.get("bbox")
        if compact in re.sub(r"\s+", "", page.normalized_text):
            return page.page_number, None
    return None, None
