"""Source observations scoped by party/option/provision; source text is never rewritten."""

import re

from app.contracts.common import Evidence
from app.contracts.review import ReviewObservation
from app.contracts.source_text import fold, has_placeholder, meaningful


def noise(line):
    f = fold(line)
    return bool(re.match(r"^(?:trang\s+\d+|website\s*:|ilaw\b|giai phap tim kiem)", f))


def party(line):
    f = fold(line).strip(" :")
    return {"ben cho vay": "lender", "ben di vay": "borrower", "ben vay": "borrower"}.get(f)


def contexts(clauses):
    owner, branch, block = None, [], None
    for c in clauses:
        lines = c.text.splitlines()
        start = None

        # A unit ends at a structural boundary, never at a transcription line wrap.
        units = []
        for i, line in enumerate(lines):
            boundary = (
                party(line)
                or re.match(r"^\s*Điều\s+\d+", line, re.I)
                or re.match(r"^\s*[\d§]+(?:\.[\d]+)+[. ]", line)
                or re.match(r"^\s*\[Lựa chọn", line, re.I)
            )
            if noise(line) or not line.strip():
                if start is not None:
                    units.append((start, i))
                    start = None
                continue
            if boundary and start is not None:
                units.append((start, i))
                start = None
            if start is None:
                start = i
        if start is not None:
            units.append((start, len(lines)))
        for a, b in units:
            quote = "\n".join(lines[a:b]).strip()
            first = lines[a].strip()
            if party(first):
                owner = party(first)
                branch = []
                block = first
            elif re.match(r"^Điều\s+\d+", first, re.I):
                owner = None
                branch = []
                block = first
            elif re.match(r"^[\d§]+(?:\.\d+)+[. ]", first):
                branch = []
                block = first.split(" ", 1)[0]
            option = re.match(r"\[Lựa chọn[^\]]+\]", first, re.I)
            if option:
                branch = [Evidence(page=c.pages[0], clause_id=c.id, quote=option.group())]
            loc = Evidence(page=c.pages[0], clause_id=c.id, quote=quote)
            yield c, quote, list(branch), owner, block, loc
            if re.search(r"Sau đây.*gọi", quote, re.I):
                branch = []


def units(clauses):
    for c, q, b, *_ in contexts(clauses):
        yield c, q, b


def borrower_role(clauses):
    header = None
    result = []
    for c in clauses:
        for line in c.text.splitlines():
            if party(line):
                header = (
                    Evidence(page=c.pages[0], clause_id=c.id, quote=line)
                    if party(line) == "borrower"
                    else None
                )
            if header:
                label = re.search(r'Sau đây[^\n]{0,60}[“"](Bên\s+[A-Z])[”"]', line, re.I)
                if label:
                    result.append(
                        (
                            label.group(1),
                            [header, Evidence(page=c.pages[0], clause_id=c.id, quote=line)],
                        )
                    )
                    header = None
    return result[0] if len(result) == 1 else (None, [])


LABELS = (
    "CMND/CCCD số|"
    "CMND số|"
    "CCCD số|"
    "Ngày cấp|"
    "Nơi cấp|"
    "Sinh năm|"
    "Điện thoại|"
    "Fax|"
    "Tên đăng ký|"
    "Trụ sở chính|"
    "GCNĐKKD số|"
    "Được cấp bởi|"
    "Đại diện bởi|"
    "Chức vụ|"
    "Hộ khẩu thường trú|"
    "Loại tài sản|"
    "Giá trị tài sản|"
    "Mục đích vay|"
    "Lãi suất|"
    "Chủ tài khoản|"
    "Tài khoản số|"
    "Tại Ngân hàng|"
    "Địa chỉ Ngân hàng"
)


def blank_parts(quote):
    for line in quote.splitlines():
        if not has_placeholder(line):
            continue
        matches = list(re.finditer(r"(?:" + LABELS + r")\s*:", line, re.I))
        if len(matches) > 1:
            for i, m in enumerate(matches):
                part = line[
                    m.start() : matches[i + 1].start() if i + 1 < len(matches) else len(line)
                ].strip()
                if has_placeholder(part):
                    yield part, part.split(":", 1)[0]
        elif has_placeholder(line):
            label = line.split(":", 1)[0].strip()
            if re.search(r"(?:lập|ký)\s+(?:và\s+ký\s+)?ngày\s*(?:…|\.)", line, re.I):
                label = "Ngày ký hợp đồng"
            yield line, label


def annotate(note):
    text = "\n".join(e.quote or "" for e in note.evidence)
    f = fold(text)
    code, params = None, {}
    if note.kind in {"template_blank", "missing_term"}:
        label = fold(note.subject or text.split(":", 1)[0])
        code = "blank_field"
        if "ngay cap" in label:
            code = "blank_id_date"
        elif label == "ngay ky hop dong":
            code = "blank_signing_date"
        elif any(word in label for word in ("thoi han", "ky han", "thoi gian", "trong vong")):
            code = "blank_cure_term" if "khac phuc" in f else "blank_loan_term"
        note.kind = (
            "missing_term" if code in {"blank_cure_term", "blank_loan_term"} else "template_blank"
        )
    elif note.kind == "prepayment_rule":
        if "khong duoc tra" in f:
            code = "prepayment_forbidden"
        else:
            code = "prepayment_terms"
            m = re.search(r"trước\s+(\d{1,3})\s*ngày", text, re.I)
            if m and "van ban" in f:
                params["notice_days"] = m.group(1)
                code = "prepayment_notice"
            if re.search(r"lai.{0,30}tinh den thoi diem.{0,25}tra", f):
                params["interest_until_payment"] = "yes"
    elif note.kind == "recall_condition":
        if re.search(r"(?:phai|can) (?:duoc )?ben .{0,20}dong y", f) and not re.search(
            r"khong (?:can|phai)", f
        ):
            code = "recall_consent"
        elif "muc dich" in f:
            code = "recall_purpose"
            params["reminder_in_quote"] = "yes" if "nhac nho" in f else "no"
    elif note.kind == "conditional_cost" and "luat su" in f:
        code = "litigation_cost"
    elif note.kind == "unclear_party":
        if re.search(r"ben vi pham.{0,20}hoan tra", f):
            code = "return_party"
    elif note.kind == "reference_check":
        code = "legal_reference"
    note.detail_code, note.params = code, params
    return note


def supports(note):
    if not note.evidence or not all(meaningful(e.quote) for e in note.evidence):
        return False
    if note.kind in {"template_blank", "missing_term"}:
        return any(has_placeholder(e.quote or "") for e in note.evidence)
    if note.kind == "conditional_cost":
        text = fold(" ".join(e.quote or "" for e in note.evidence))
        return any(
            trigger in text
            for trigger in (
                "tranh chap",
                "kien",
                "vi pham",
                "neu ",
                "truong hop",
                "cham tra",
            )
        )
    return True


def collect(clauses):
    notes = []
    borrower, role_sources = borrower_role(clauses)
    for c, quote, branch, owner, block, loc in contexts(clauses):
        f = fold(quote)

        def add(kind, evidence=None, loc=loc, branch=branch, owner=owner, block=block):
            n = ReviewObservation(
                kind=kind,
                evidence=evidence or [loc],
                applicability=branch,
                owner=owner,
                block=block,
                group="parties" if owner else "loan",
            )
            if supports(n):
                notes.append(annotate(n))

        for part, label in blank_parts(quote):
            n = ReviewObservation(
                kind="template_blank",
                subject=label,
                owner=owner,
                block=block,
                group="parties"
                if owner
                else "payment"
                if any(t in fold(label) for t in ("tai khoan", "ngan hang"))
                else "loan",
                evidence=[Evidence(page=c.pages[0], clause_id=c.id, quote=part)],
                applicability=branch,
            )
            notes.append(annotate(n))
        if re.search(r"\b\d{1,4}/\d{4}/(?:NĐ|ND|QH|TT)", quote, re.I):
            add("reference_check")
        if "truoc han" in f or "chua den han" in f:
            if re.search(r"nhan lai|doi lai|thu hoi|yeu cau.{0,35}tra lai", f):
                add("recall_condition")
            elif re.search(r"tra (?:no )?truoc han", f):
                add("prepayment_rule")
        if "thua kien" in f and "chi phi" in f:
            add("conditional_cost")
        if re.search(r"ben vi pham.{0,20}hoan tra", f):
            add("unclear_party")
        account = re.search(r"tài khoản(?:\s+ngân hàng)?\s+(?:của\s+)?(Bên\s+[A-Z])", quote, re.I)
        if (
            account
            and borrower
            and fold(account.group(1)) == fold(borrower)
            and re.search(r"hoan tra|tra no|tra (?:lai )?bang tien", f)
        ):
            add("unclear_party", [loc] + role_sources)
            notes[-1].detail_code = "recipient_is_borrower"
            notes[-1].params = {"recipient": account.group(1)}
    return notes


def merge_notes(model_notes, clauses):
    notes = collect(clauses)
    contexts_list = list(contexts(clauses))
    borrower, _ = borrower_role(clauses)
    for note in model_notes:
        # A source unit supplies the actual branch and the complete paragraph.
        matched = next(
            (
                u
                for u in contexts_list
                if any(
                    e.clause_id == u[0].id and e.quote and e.quote in u[1] for e in note.evidence
                )
            ),
            None,
        )
        if matched:
            c, q, branch, owner, block, loc = matched
            note.applicability = branch or [
                e
                for e in note.applicability
                if e.clause_id == c.id and e.quote in q and fold(e.quote).startswith("neu ")
            ]
            note.owner = owner
            note.block = block
            if note.kind not in {"template_blank", "missing_term", "unselected_option"}:
                note.evidence = [loc] + [e for e in note.evidence if e.clause_id != c.id]
        if note.kind in {"template_blank", "missing_term"}:
            # Re-derive all fields inside the supplied evidence; never propagate a
            # model's first-option label over a mixed block.
            if matched and any(
                n.kind in {"template_blank", "missing_term"}
                and any(e.clause_id == matched[0].id and e.quote in matched[1] for e in n.evidence)
                for n in notes
            ):
                continue
            if not matched:
                continue
            for part, label in blank_parts(matched[1]):
                n = ReviewObservation(
                    kind="template_blank",
                    subject=label,
                    owner=matched[3],
                    block=matched[4],
                    group="parties" if matched[3] else "loan",
                    evidence=[
                        Evidence(page=matched[0].pages[0], clause_id=matched[0].id, quote=part)
                    ],
                    applicability=matched[2],
                )
                notes.append(annotate(n))
            continue
        note = annotate(note)
        text = "\n".join(e.quote or "" for e in note.evidence)
        account = re.search(r"tài khoản(?:\s+ngân hàng)?\s+(?:của\s+)?(Bên\s+[A-Z])", text, re.I)
        if (
            note.kind == "unclear_party"
            and account
            and borrower
            and fold(account.group(1)) != fold(borrower)
        ):
            continue
        same = next(
            (
                n
                for n in notes
                if n.kind == note.kind
                and n.owner == note.owner
                and n.applicability == note.applicability
                and any(
                    a.clause_id == b.clause_id and (a.quote in b.quote or b.quote in a.quote)
                    for a in n.evidence
                    for b in note.evidence
                )
            ),
            None,
        )
        if same:
            continue
        notes.append(note)
    return notes
