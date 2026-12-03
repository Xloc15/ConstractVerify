import re

from app.contracts.extraction import ExtractionResult, UnaccountedAmount

from .vn_money import parse_money


def amount_context(text: str, start: int, end: int) -> str:
    """Keep complete source sentences around a matched amount, never slice words.

    Dots inside money/date tokens are not sentence boundaries. Semicolons stay
    with the sentence because the following part can qualify a fee or obligation.
    """
    boundaries = list(re.finditer(r"[.!?](?=\s|$)|\n+", text))
    left = max((m.end() for m in boundaries if m.end() <= start), default=0)
    right = next((m.end() for m in boundaries if m.start() >= end), len(text))
    return text[left:right].strip()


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
            missing.append(
                UnaccountedAmount(
                    id=f"u{len(missing) + 1}",
                    raw_text=match.group(),
                    amount=amount,
                    page=clause.pages[0],
                    clause_id=clause.id,
                    context=amount_context(clause.text, match.start(), match.end()),
                )
            )
    return missing
