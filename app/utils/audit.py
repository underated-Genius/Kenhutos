"""
KenHut OS — Audit Log
Records all create/edit/delete actions with user, timestamp, and details.
Stored in SQLite audit_logs table.
"""
from datetime import datetime
from flask import request
from app.utils.auth import get_current_user


def log_action(db, action: str, entity_type: str, entity_id: int = None,
               details: str = None, user_id: int = None):
    """
    Record an auditable action.
    
    Args:
        db: database connection
        action: 'CREATE', 'UPDATE', 'DELETE', 'LOGIN', 'LOGOUT', 'LOGIN_FAILED'
        entity_type: 'member', 'student', 'donation', 'fee_payment', 'user', etc.
        entity_id: ID of the affected record
        details: human-readable description of what changed
        user_id: override the current user (for login events)
    """
    try:
        if user_id is None:
            user = get_current_user()
            user_id = user['id'] if user else None
        
        ip = request.headers.get('X-Forwarded-For', request.remote_addr) if request else None
        
        db.execute("""
            INSERT INTO audit_logs 
                (user_id, action, entity_type, entity_id, details, ip_address, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, action, entity_type, entity_id, details, ip,
              datetime.utcnow().isoformat()))
        db.commit()
    except Exception:
        pass  # Never let audit failure break normal operation


def get_audit_trail(db, entity_type: str = None, entity_id: int = None,
                    limit: int = 50) -> list:
    """Retrieve audit log entries."""
    where, params = [], []
    if entity_type:
        where.append("entity_type = ?"); params.append(entity_type)
    if entity_id:
        where.append("entity_id = ?"); params.append(entity_id)
    w = ("WHERE " + " AND ".join(where)) if where else ""
    return db.execute(f"""
        SELECT al.*, u.full_name as user_name, u.username
        FROM audit_logs al
        LEFT JOIN users u ON al.user_id = u.id
        {w}
        ORDER BY al.created_at DESC
        LIMIT ?
    """, params + [limit]).fetchall()
