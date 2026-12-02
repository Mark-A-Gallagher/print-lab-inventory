from sqlalchemy.orm import Session

from app.models import PrintRequest, Spool


def lowest_available_spool_id(db: Session) -> int:
    """Return the lowest positive integer not used by an existing spool."""
    used = {
        row[0]
        for row in db.query(Spool.id).order_by(Spool.id).all()
        if row[0] is not None
    }
    candidate = 1
    while candidate in used:
        candidate += 1
    return candidate


def lowest_available_ticket_id(db: Session) -> int:
    """Return the lowest positive integer not used by an active ticket."""
    used = {
        row[0]
        for row in db.query(PrintRequest.id)
        .filter(PrintRequest.is_deleted.is_(False))
        .order_by(PrintRequest.id)
        .all()
        if row[0] is not None
    }
    candidate = 1
    while candidate in used:
        candidate += 1
    return candidate
