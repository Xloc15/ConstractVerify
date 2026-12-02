"""Retain readable relative repayment text when no structured schedule was returned.

This is a conservative source locator, not a classifier, calculator or legal rule.
It only enriches absent fields with partial/null evidence for human confirmation.
"""

import re
import unicodedata

from app.contracts.common import Evidence
from app.contracts.extraction import ExtractionResult


def _fold(text: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
        if not unicodedata.combining(c)
    )


def retain_repayment_context(result: ExtractionResult) -> None:
    patterns = {
        "repayment": (
            r"(?:hoan tr[a]?|tr[a]? (?:no|n|tai s[a]?n|lai|toan bo)).{0,240}"
            r"(?:khi d[e]?n h[a]?n|ngay den han|den han thanh toan)"
        ),
        "prepayment": r"tr[a]? (?:no |n )?tr[u]?oc h[a]?n",
    }
    for name, pattern in patterns.items():
        field = getattr(result.fields, name)
        if field.status != "not_stated":
            continue
        for clause in result.clauses:
            lines = clause.text.splitlines()
            for index in range(len(lines)):
                # Adjacent lines only; never join separate numbered provisions.
                end = index + 1
                while end < len(lines) and end - index < 5:
                    if re.match(r"^\s*(?:\d+[.)]|\[)", lines[end]):
                        break
                    if lines[end - 1].rstrip().endswith((".", ";")):
                        break
                    end += 1
                quote = "\n".join(lines[index:end])
                if not re.search(pattern, _fold(quote), flags=re.DOTALL):
                    continue
                # Null deliberately keeps the calculation gate closed. The original
                # sentence retains conditions/alternatives without inventing dates.
                replacement = type(field)(
                    value=None,
                    status="ambiguous",
                    data_state="partial",
                    raw_text=quote,
                    confidence=None,
                    evidence=Evidence(page=clause.pages[0], clause_id=clause.id, quote=quote),
                )
                setattr(result.fields, name, replacement)
                break
            if getattr(result.fields, name).status != "not_stated":
                break
