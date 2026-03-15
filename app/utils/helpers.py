"""KenHut OS — Helper utilities"""
import random, string
from datetime import datetime, date


def generate_member_number(db) -> str:
    count = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    return f"KH-{(count + 1):05d}"

def generate_donation_receipt(db) -> str:
    now = datetime.now()
    count = db.execute("SELECT COUNT(*) FROM donations").fetchone()[0]
    return f"RCP-{now.strftime('%Y%m')}-{(count+1):04d}"

def generate_fee_receipt(db) -> str:
    now = datetime.now()
    count = db.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0]
    return f"SCH-{now.strftime('%Y%m')}-{(count+1):04d}"

def generate_admission_number(db) -> str:
    year = datetime.now().year
    count = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    return f"KHS/{year}/{(count + 1):04d}"

def generate_employee_number(db) -> str:
    year = datetime.now().year
    count = db.execute("SELECT COUNT(*) FROM teachers").fetchone()[0]
    return f"EMP/{year}/{(count + 1):03d}"

def format_kes(value) -> str:
    try:
        return f"KES {float(value):,.2f}"
    except (ValueError, TypeError):
        return "KES 0.00"

def format_date_ke(d) -> str:
    if not d:
        return "—"
    try:
        if isinstance(d, str) and d:
            d = d[:10]  # take date part only
            dt = datetime.strptime(d, "%Y-%m-%d")
            return dt.strftime("%d %b %Y")
        if isinstance(d, (date, datetime)):
            return d.strftime("%d %b %Y")
    except Exception:
        pass
    return str(d) if d else "—"

def get_dashboard_stats(db, current_year=None, current_month=None) -> dict:
    """Collect all stats needed for the dashboard."""
    # Membership stats
    total_members = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    active_members = db.execute(
        "SELECT COUNT(*) FROM members WHERE membership_status = 'Active'"
    ).fetchone()[0]
    baptisms_year = db.execute(
        "SELECT COUNT(*) FROM members WHERE strftime('%Y', baptism_date) = ?",
        (str(datetime.now().year),)
    ).fetchone()[0]
    by_gender = db.execute(
        "SELECT gender, COUNT(*) as cnt FROM members WHERE gender IS NOT NULL GROUP BY gender"
    ).fetchall()

    # School stats
    total_students = db.execute(
        "SELECT COUNT(*) FROM students WHERE is_active = 1"
    ).fetchone()[0]
    by_grade = db.execute(
        "SELECT current_grade, COUNT(*) as cnt FROM students WHERE is_active = 1 GROUP BY current_grade"
    ).fetchall()
    today_str = date.today().isoformat()
    present_today = db.execute(
        "SELECT COUNT(*) FROM attendances WHERE date = ? AND status = 'Present'",
        (today_str,)
    ).fetchone()[0]
    absent_today = db.execute(
        "SELECT COUNT(*) FROM attendances WHERE date = ? AND status = 'Absent'",
        (today_str,)
    ).fetchone()[0]

    # Fees
    year = current_year or datetime.now().year
    month = current_month or datetime.now().month
    fee_month = db.execute(
        "SELECT COALESCE(SUM(amount_paid), 0) FROM fee_payments WHERE strftime('%Y', payment_date) = ? AND strftime('%m', payment_date) = ?",
        (str(year), f"{month:02d}")
    ).fetchone()[0]
    outstanding = db.execute(
        "SELECT COALESCE(SUM(balance), 0) FROM fee_payments WHERE balance > 0"
    ).fetchone()[0]

    # Donations this year
    total_donations = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM donations WHERE strftime('%Y', donation_date) = ?",
        (str(year),)
    ).fetchone()[0]

    return {
        "membership": {
            "total": total_members,
            "active": active_members,
            "inactive": total_members - active_members,
            "baptisms_this_year": baptisms_year or 0,
            "by_gender": {row["gender"]: row["cnt"] for row in by_gender}
        },
        "school": {
            "total_students": total_students,
            "by_grade": {row["current_grade"]: row["cnt"] for row in by_grade},
            "present_today": present_today or 0,
            "absent_today": absent_today or 0,
            "fee_this_month": float(fee_month),
            "outstanding_fees": float(outstanding)
        },
        "total_donations_year": float(total_donations)
    }

def get_donation_summary(db, year=None, month=None) -> dict:
    params = []
    where = []
    if year:
        where.append("strftime('%Y', donation_date) = ?")
        params.append(str(year))
    if month:
        where.append("strftime('%m', donation_date) = ?")
        params.append(f"{month:02d}")
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    rows = db.execute(
        f"""SELECT donation_type, SUM(amount) as total, COUNT(*) as cnt
            FROM donations {where_sql}
            GROUP BY donation_type ORDER BY total DESC""",
        params
    ).fetchall()
    grand_total = sum(r["total"] or 0 for r in rows)
    return {
        "by_type": [{"type": r["donation_type"], "total": float(r["total"] or 0), "count": r["cnt"]} for r in rows],
        "grand_total": float(grand_total)
    }

def get_monthly_donations(db, year: int) -> list:
    rows = db.execute(
        """SELECT strftime('%m', donation_date) as month, SUM(amount) as total
           FROM donations WHERE strftime('%Y', donation_date) = ?
           GROUP BY month ORDER BY month""",
        (str(year),)
    ).fetchall()
    monthly = {i: 0.0 for i in range(1, 13)}
    for r in rows:
        monthly[int(r["month"])] = float(r["total"] or 0)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return [{"month": months[i], "total": monthly[i + 1]} for i in range(12)]

def get_upcoming_events(db, limit=5) -> list:
    now = datetime.utcnow().isoformat()
    return db.execute(
        "SELECT * FROM events WHERE start_date >= ? ORDER BY start_date LIMIT ?",
        (now, limit)
    ).fetchall()

def get_recent_donations(db, limit=10) -> list:
    return db.execute(
        """SELECT d.*, m.first_name || ' ' || m.last_name as member_name, m.id as member_id
           FROM donations d
           LEFT JOIN members m ON d.member_id = m.id
           ORDER BY donation_date DESC LIMIT ?""",
        (limit,)
    ).fetchall()
