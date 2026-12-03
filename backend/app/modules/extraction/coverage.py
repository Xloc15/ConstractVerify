import bisect
import re

from app.contracts.extraction import ExtractionResult, UnaccountedAmount

from .vn_money import parse_money

# Chữ viết tắt thường gặp: dấu chấm sau chúng không kết thúc câu ("TP. Hồ Chí Minh", "v.v. và").
_ABBREVIATIONS = {
    "tp", "q", "p", "tx", "tt", "h", "ths", "ts", "pgs", "gs", "bs", "ks", "cn",
    "v.v", "vv", "st", "sđt", "đt", "cmnd", "cccd",
}  # fmt: skip
_SENTENCE_END = re.compile(r"[.!?…](?=\s|$)")
# Xuống dòng chỉ là ranh giới khi sau đó là đoạn/mục mới; dòng ngắt giữa câu (PDF, OCR) được nối.
_NEW_BLOCK = re.compile(
    r"\n\s*\n"
    r"|\n(?=[ \t]*(?:Điều\b|ĐIỀU\b|Khoản\s+\d|Mục\s+\d|\d+(?:\.\d+)*[.)]\s|[a-zđ]\)\s|[-•+*]\s))"
)
MAX_CONTEXT = 280
"""Câu quá dài (bảng phí, đoạn OCR không dấu câu) chỉ giữ một khung quanh số tiền."""


def sentence_bounds(text: str) -> list[int]:
    """Vị trí kết thúc các câu trong một điều khoản; tính một lần cho mọi số tiền của điều khoản."""
    ends = []
    for m in _SENTENCE_END.finditer(text):
        word = re.search(r"(\S+)$", text[: m.start()])
        token = word.group(1).lower() if word else ""
        if token in _ABBREVIATIONS or len(token) == 1 or token.isdigit():
            continue  # "TP.", "V." (viết tắt tên), "1." / "Điều 5." (số mục)
        following = re.match(r"\s*(\S)", text[m.end() :])
        if following and following.group(1).islower():
            continue  # câu tiếp diễn bằng chữ thường: dấu chấm không kết thúc câu
        ends.append(m.end())
    ends.extend(m.end() for m in _NEW_BLOCK.finditer(text))
    return sorted(set(ends))


def amount_context(text: str, start: int, end: int, bounds: list[int] | None = None) -> str:
    """Câu nguồn trọn vẹn chứa số tiền, không cắt giữa từ; dòng bị ngắt được nối lại.

    Dấu chấm trong số tiền/ngày, sau chữ viết tắt hoặc số mục không phải ranh giới câu. Dấu chấm
    phẩy giữ trong câu để người dùng thấy điều kiện đi kèm; `confirm.linking` tự thu hẹp về vế
    chứa số tiền khi phân loại. Câu dài hơn `MAX_CONTEXT` chỉ giữ một khung quanh số tiền.
    """
    bounds = sentence_bounds(text) if bounds is None else bounds
    i = bisect.bisect_right(bounds, start)
    left = bounds[i - 1] if i else 0
    j = bisect.bisect_left(bounds, end)
    right = bounds[j] if j < len(bounds) else len(text)
    prefix = suffix = ""
    if right - left > MAX_CONTEXT:
        half = (MAX_CONTEXT - (end - start)) // 2
        lo, hi = max(left, start - half), min(right, end + half)
        if lo > left:
            space = text.find(" ", lo, start)
            lo, prefix = (space + 1 if space >= 0 else start), "…"
        if hi < right:
            space = text.rfind(" ", end, hi)
            hi, suffix = (space if space >= 0 else end), "…"
        left, right = lo, hi
    return prefix + " ".join(text[left:right].split()) + suffix


def find_unaccounted(result: ExtractionResult, units: list[str]) -> list[UnaccountedAmount]:
    # An amount is covered by an evidence span, not by a global set of numbers.
    spans: dict[str, list[tuple[int, int]]] = {}
    clauses = {c.id: c for c in result.clauses}
    units_pattern = "|".join(re.escape(u) for u in sorted(units, key=len, reverse=True))
    pattern = re.compile(
        r"(?<![\w.])\d+(?:\.\d{3})*(?:,\d+)?\s*(?:" + units_pattern + r")(?!\w)", re.I
    )

    def amounts(value):
        if isinstance(value, dict):
            found = set()
            for key, item in value.items():
                if (
                    key
                    in {
                        "value",
                        "amount",
                        "total_amount",
                        "principal_part",
                        "interest_part",
                        "per_principal",
                        "fee_amount",
                    }
                    and type(item) is int
                ):
                    found.add(item)
                elif isinstance(item, (list, dict)):
                    found.update(amounts(item))
            return found
        if isinstance(value, list):
            return set().union(*(amounts(item) for item in value))
        return set()

    def walk(value):
        if isinstance(value, dict):
            evidence = value.get("evidence")
            if evidence and evidence.get("quote") and evidence["clause_id"] in clauses:
                text, quote = clauses[evidence["clause_id"]].text, evidence["quote"]
                start = text.find(quote)
                # Repeated identical evidence is ambiguous; don't hide the other occurrence.
                if start >= 0:
                    represented = amounts(value)
                    for match in pattern.finditer(quote):
                        try:
                            amount = parse_money(match.group())
                        except ValueError:
                            continue
                        if amount in represented:
                            spans.setdefault(evidence["clause_id"], []).append(
                                (start + match.start(), start + match.end())
                            )
            for key, item in value.items():
                if key not in {"clauses", "contract_type_signals", "document", "parties"}:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(result.model_dump())
    missing = []
    for clause in result.clauses:
        bounds = None  # chỉ tính khi điều khoản thật sự có số tiền chưa giải thích
        for match in pattern.finditer(clause.text):
            if any(
                start <= match.start() and end >= match.end()
                for start, end in spans.get(clause.id, [])
            ):
                continue
            try:
                amount = parse_money(match.group())
            except ValueError:
                amount = None
            if bounds is None:
                bounds = sentence_bounds(clause.text)
            missing.append(
                UnaccountedAmount(
                    id=f"u{len(missing) + 1}",
                    raw_text=match.group(),
                    amount=amount,
                    page=clause.pages[0],
                    clause_id=clause.id,
                    context=amount_context(clause.text, match.start(), match.end(), bounds),
                )
            )
    return missing
