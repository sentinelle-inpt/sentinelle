"""Names that may mean the same item. People decide; the decision then applies to the past and to every later run."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from data_engine.processing.matching import uncertain_pairs
from sentinelle_contracts import EntityType

from .models import Entity, Execution, MatchReview, Observation, ProcessedRecord

MAX_OPEN = 200


def aliases(db: Session, project_id: UUID) -> dict[str, dict[str, str]]:
    """entity type -> {name written elsewhere: name kept}. Chains are followed: A = B and B = C give A = C."""
    out: dict[str, dict[str, str]] = {}
    for r in db.scalars(select(MatchReview).where(MatchReview.project_id == project_id, MatchReview.status == "same").order_by(MatchReview.decided_at)):
        names = out.setdefault(r.entity_type, {})
        names[r.name_b] = r.name_a
        for k, v in list(names.items()):
            if v == r.name_b:
                names[k] = r.name_a
    return out


def ask(db: Session, project_id: UUID, types: list[EntityType], new: dict[str, set[str]], known: dict[str, list[str]]) -> int:
    seen = {(r.entity_type, r.name_a, r.name_b) for r in db.scalars(select(MatchReview).where(MatchReview.project_id == project_id))}
    room = MAX_OPEN - len(seen)
    count = 0
    for t in types:
        units = {u: v for a in t.attributes if a.key in t.variant_on for u, v in a.units.items()}
        pairs = uncertain_pairs(sorted(new.get(t.key, set())), known.get(t.key, []), ignore_words=t.ignore_words, units=units, threshold=t.match_threshold)
        for a, b, score in sorted(pairs, key=lambda x: -x[2]):
            if count < room and (t.key, a, b) not in seen and (t.key, b, a) not in seen:
                db.add(MatchReview(project_id=project_id, entity_type=t.key, name_a=a, name_b=b, score=score))
                count += 1
    return count


def join(db: Session, r: MatchReview) -> int:
    """Everything known under `name_b` moves to `name_a`. Returns how many measurements moved."""
    def entity(name: str) -> Entity | None:
        return db.scalar(select(Entity).where(Entity.project_id == r.project_id, Entity.entity_type == r.entity_type, Entity.name == name))
    keep, drop = entity(r.name_a), entity(r.name_b)
    db.execute(update(ProcessedRecord).where(ProcessedRecord.execution_id.in_(select(Execution.id).where(Execution.project_id == r.project_id)),
                                             ProcessedRecord.entity_type == r.entity_type, ProcessedRecord.entity == r.name_b)
               .values(entity=r.name_a).execution_options(synchronize_session=False))
    if drop is None:
        return 0
    if keep is None:
        drop.name = r.name_a
        return 0
    moved = db.execute(update(Observation).where(Observation.entity_id == drop.id).values(entity_id=keep.id).execution_options(synchronize_session=False))
    db.flush()
    db.expire_all()
    db.delete(drop)
    return int(moved.rowcount)  # type: ignore[attr-defined]
