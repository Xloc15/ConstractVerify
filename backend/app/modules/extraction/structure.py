"""Conservative line structure. Original clauses and their identifiers remain untouched."""

import re

from app.contracts.common import Evidence
from app.contracts.document_structure import SourceFact, SourceUnit
from app.contracts.source_text import fold


def party_header(line):
    f = fold(line).strip()
    m = re.match(
        r"^(?:ben\s+([a-z])\s*[.:-]\s*)?"
        r"(ben cho vay|ben di vay|ben vay tien|ben vay|nguoi cho vay|nguoi vay)\b",
        f,
    )
    if not m:
        return None
    # Avoid treating an ordinary obligation sentence as a party definition.
    tail = f[m.end() :].lstrip()
    if tail and not tail.startswith((":", "la ", "ong", "ba", "-")):
        return None
    role = "lender" if "cho vay" in m[2] else "borrower"
    return role, m[1].upper() if m[1] else None


def build(clauses):
    units, facts = [], []
    owner = label = article = provision = None
    for clause in clauses:
        for n, line in enumerate(clause.text.splitlines(), 1):
            if not line.strip():
                continue
            f = fold(line)
            ev = Evidence(page=clause.pages[0], clause_id=clause.id, quote=line)
            kind, selection = "content", None
            header = party_header(line)
            a = re.match(r"^dieu\s+(\d+)\b", f)
            p = re.match(r"^\s*(\d+(?:\.\s*\d+)+)\b", line)
            if a:
                article, provision, owner, label = a[1], None, None, None
            if p:
                provision = re.sub(r"\s+", "", p[1])
                article = provision.split(".")[0]
            if header:
                owner, label = header
                kind = "party"
            if re.match(r"^(?:trang\s+\d+|website\s*:|ilaw\b|du lieu gia lap\s*[-–])", f):
                kind = "header_footer"
            elif (
                re.match(r"^(?:\[?(?:lua chon|da chon)|nhanh\b)", f)
                or "co the chon cac phuong thuc" in f
            ):
                kind = "option"
                selection = (
                    "not_applicable"
                    if "khong ap dung" in f
                    else "selected"
                    if "da chon" in f
                    else "unresolved"
                )
            refs = re.findall(r"\b(?:khoan|dieu)\s+(\d+(?:\.\d+)*)", f)
            units.append(
                SourceUnit(
                    evidence=ev,
                    line_start=n,
                    line_end=n,
                    article=article,
                    provision=provision,
                    owner=owner,
                    party_label=label,
                    kind=kind,
                    selection=selection,
                    references=refs,
                )
            )
            field = None
            if re.search(
                r"chuyen giao thanh|giai ngan.*(?:dot|lan)|giao tien.*dot", f
            ) and not re.search(r"khong\s+(?:giai ngan|giao tien|chuyen giao)|khong ap dung", f):
                field = "disbursement_plan"
            elif "thoi han vay" in f:
                field = "term"
            elif re.search(r"(?:lap va ky|hom nay|ngay.*thang.*nam)", f):
                field = "signing_date"
            if field and (
                field == "disbursement_plan" or re.search(r"\.{3,}|…|_{3,}|\[\s*\]", line)
            ):
                facts.append(SourceFact(field=field, evidence=ev))
    return units, facts
