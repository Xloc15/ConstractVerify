"""Ground observations and coverage before they enter a Report."""

from app.contracts.common import Evidence
from app.contracts.review import ReviewObservation
from app.contracts.source_text import meaningful

from .source_notes import supports


def validate_observations(items, clauses):
    by_id = {c.id: c for c in clauses}
    good, rejected = [], 0
    for item in items:
        groups = []
        valid = True
        for source in [item.evidence, item.applicability]:
            locations = []
            for loc in source:
                clause = by_id.get(loc.clause_id)
                if clause is None or loc.page not in clause.pages:
                    valid = False
                    break
                quote = loc.quote
                start, end = getattr(loc, "line_start", None), getattr(loc, "line_end", None)
                if start is not None or end is not None:
                    lines = clause.text.splitlines()
                    if start is None or end is None or not 1 <= start <= end <= len(lines):
                        valid = False
                        break
                    quote = "\n".join(lines[start - 1 : end])
                if not meaningful(quote) or quote not in clause.text:
                    valid = False
                    break
                locations.append(Evidence(page=loc.page, clause_id=loc.clause_id, quote=quote))
            groups.append(locations)
        if valid:
            note = ReviewObservation(kind=item.kind, evidence=groups[0], applicability=groups[1])
            if not supports(note):
                rejected += 1
                continue
            if note not in good:
                good.append(note)
        else:
            rejected += 1
    return good, rejected
