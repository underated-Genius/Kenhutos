from flask import Blueprint, render_template, redirect, current_app, request
from app.database import get_db_wrapped as get_db
from app.utils.auth import login_required, get_current_user
from datetime import datetime

bp = Blueprint('dashboard', __name__)


def _ctx(user):
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return {'user': user, 'user_initials': initials}


@bp.route('/')
@login_required
def index():
    user = get_current_user()
    role = user['role']
    db = get_db()
    year = current_app.config.get('CURRENT_YEAR', 2025)
    month = datetime.now().month

    stats = {}

    # Church stats
    if role in ('SUPER_ADMIN','ADMIN','CHURCH_STAFF','CHURCH_TREASURER','MEMBER'):
        stats['total_members'] = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        stats['active_members'] = db.execute("SELECT COUNT(*) FROM members WHERE membership_status='Active'").fetchone()[0]

    # Church finance (treasurer only)
    if role in ('SUPER_ADMIN','CHURCH_TREASURER','ADMIN'):
        stats['monthly_donations'] = db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM donations WHERE strftime('%Y',donation_date)=? AND strftime('%m',donation_date)=?",
            (str(year), f'{month:02d}')
        ).fetchone()[0]
        stats['donation_count'] = db.execute(
            "SELECT COUNT(*) FROM donations WHERE strftime('%Y',donation_date)=? AND strftime('%m',donation_date)=?",
            (str(year), f'{month:02d}')
        ).fetchone()[0]
        # Monthly data for chart
        monthly_rows = db.execute(
            "SELECT strftime('%m',donation_date) m, SUM(amount) t FROM donations WHERE strftime('%Y',donation_date)=? GROUP BY m ORDER BY m",
            (str(year),)
        ).fetchall()
        monthly = {i: 0.0 for i in range(1,13)}
        for r in monthly_rows:
            monthly[int(r['m'])] = float(r['t'] or 0)
        MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
        stats['donation_monthly_data'] = [{'label': MONTHS[i], 'amount': monthly[i+1]} for i in range(12)]
        stats['recent_donations'] = db.execute(
            "SELECT donation_type, amount, payment_method, donation_date FROM donations ORDER BY id DESC LIMIT 6"
        ).fetchall()

    # School stats
    if role in ('SUPER_ADMIN','ADMIN','SCHOOL_HEAD','SCHOOL_BURSAR','TEACHER','PARENT'):
        stats['total_students'] = db.execute("SELECT COUNT(*) FROM students WHERE is_active=1").fetchone()[0]
        stats['total_classrooms'] = db.execute("SELECT COUNT(*) FROM classrooms WHERE academic_year=?", (year,)).fetchone()[0]
        stats['total_teachers'] = db.execute("SELECT COUNT(*) FROM teachers WHERE is_active=1").fetchone()[0]

    # Grade enrollment for chart
    if role in ('SUPER_ADMIN','ADMIN','SCHOOL_HEAD','SCHOOL_BURSAR','TEACHER'):
        grade_rows = db.execute(
            "SELECT current_grade, COUNT(*) cnt FROM students WHERE is_active=1 GROUP BY current_grade ORDER BY current_grade"
        ).fetchall()
        stats['grade_enrollment'] = [(r['current_grade'], r['cnt']) for r in grade_rows]

    # Fee stats
    if role in ('SUPER_ADMIN','SCHOOL_BURSAR','SCHOOL_HEAD','ADMIN'):
        term = current_app.config.get('CURRENT_TERM', 1)
        exp = db.execute("SELECT COALESCE(SUM(amount_due),0) FROM fee_payments WHERE academic_year=? AND term=?", (year, term)).fetchone()[0]
        coll = db.execute("SELECT COALESCE(SUM(amount_paid),0) FROM fee_payments WHERE academic_year=? AND term=?", (year, term)).fetchone()[0]
        out = db.execute("SELECT COALESCE(SUM(balance),0) FROM fee_payments WHERE academic_year=? AND term=? AND balance>0", (year, term)).fetchone()[0]
        stats['fee_collected'] = float(coll)
        stats['fee_outstanding'] = float(out)
        stats['fee_collection_rate'] = round((coll/exp*100),1) if exp > 0 else 0
        breakdown = db.execute(
            "SELECT status, COUNT(*) cnt FROM fee_payments GROUP BY status ORDER BY cnt DESC"
        ).fetchall()
        stats['fee_status_breakdown'] = [(r['status'], r['cnt']) for r in breakdown]

    # Users count (admin)
    if role in ('SUPER_ADMIN','ADMIN'):
        stats['total_users'] = db.execute("SELECT COUNT(*) FROM users WHERE is_active=1").fetchone()[0]

    # Upcoming events
    if role in ('SUPER_ADMIN','ADMIN','CHURCH_STAFF','CHURCH_TREASURER','MEMBER'):
        now = datetime.now().isoformat()
        stats['upcoming_events'] = db.execute(
            "SELECT * FROM events WHERE start_date >= ? AND status='Upcoming' ORDER BY start_date LIMIT 4",
            (now,)
        ).fetchall()

    db.close()
    return render_template('dashboard/index.html',
        stats=stats, active_page='dashboard',
        settings=current_app.config, **_ctx(user))


from flask import Blueprint as _Blueprint

treasurer_bp = _Blueprint('treasurer', __name__, url_prefix='/treasurer')


@treasurer_bp.route('/school-report')
def school_report():
    from app.utils.auth import get_current_user, login_required as _lr
    from app.database import get_db_wrapped as get_db
    from flask import render_template, redirect, request, current_app
    user = get_current_user()
    if not user or user['role'] not in ('SUPER_ADMIN', 'CHURCH_TREASURER', 'ADMIN'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))
    term = int(request.args.get('term', current_app.config.get('CURRENT_TERM', 1)))
    # Log access
    try:
        db.execute(
            "INSERT INTO treasurer_access_log (user_id,report_type,academic_year,term,ip_address) VALUES (?,?,?,?,?)",
            (user['id'], 'school_finance_summary', year, term, request.remote_addr)
        )
        db.commit()
    except Exception:
        pass
    total_expected = db.execute(
        "SELECT COALESCE(SUM(amount_due),0) FROM fee_payments WHERE academic_year=? AND term=?", (year, term)
    ).fetchone()[0]
    total_collected = db.execute(
        "SELECT COALESCE(SUM(amount_paid),0) FROM fee_payments WHERE academic_year=? AND term=?", (year, term)
    ).fetchone()[0]
    outstanding = db.execute(
        "SELECT COALESCE(SUM(balance),0) FROM fee_payments WHERE academic_year=? AND term=? AND balance>0", (year, term)
    ).fetchone()[0]
    fee_types = db.execute(
        "SELECT fee_type, SUM(amount_due) expected, SUM(amount_paid) collected FROM fee_payments WHERE academic_year=? AND term=? GROUP BY fee_type ORDER BY expected DESC",
        (year, term)
    ).fetchall()
    db.close()
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return render_template('treasurer/school_report.html',
        user=user, user_initials=initials,
        total_expected=float(total_expected),
        total_collected=float(total_collected),
        outstanding=float(outstanding),
        fee_types=fee_types,
        year=year, term=term,
        active_page='treasurer_school')
