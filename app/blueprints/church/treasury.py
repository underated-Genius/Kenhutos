"""
KenHut OS — Treasury Blueprint
Manages fund requests from departments, disbursements, SDA hierarchy remittances,
and comprehensive financial reporting.
"""
from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.auth import login_required, get_current_user
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from datetime import datetime

treasury_bp = Blueprint('treasury', __name__, url_prefix='/church/treasury')

PAYMENT_METHODS = ['Cash', 'M-Pesa', 'Bank Transfer', 'Cheque']
REMITTANCE_TYPES = [
    'Tithe Remittance (10% to Conference)',
    'Combined Budget (Conference share)',
    'Mission Offering',
    'Union Investment Fund',
    'Division Special Projects',
    'Conference Building Fund',
    'World Mission Budget',
]
SDA_ENTITIES = [
    'Central Kenya Conference',
    'East Kenya Union',
    'East-Central Africa Division (EAD)',
    'General Conference',
]
FUND_CATEGORIES = [
    'Operations', 'Ministry Activity', 'Evangelism Campaign',
    'Equipment / Materials', 'Welfare / Assistance',
    'Education / Training', 'Repairs / Maintenance', 'Other'
]


def _ctx(user):
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return {'user': user, 'user_initials': initials}


def _treasurer_only(user):
    return user['role'] in ('SUPER_ADMIN', 'CHURCH_TREASURER')


# ── TREASURY DASHBOARD ─────────────────────────────────────────────────────────
@treasury_bp.route('/')
@login_required
def treasury_home():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER', 'CHURCH_BOARD_MEMBER'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))
    month = datetime.now().month

    # Current month income
    monthly_income = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM donations WHERE strftime('%Y',donation_date)=? AND strftime('%m',donation_date)=?",
        (str(year), f'{month:02d}')
    ).fetchone()[0]

    # YTD totals
    ytd_income = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM donations WHERE strftime('%Y',donation_date)=?",
        (str(year),)
    ).fetchone()[0]
    ytd_disbursed = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM fund_disbursements WHERE strftime('%Y',disbursement_date)=?",
        (str(year),)
    ).fetchone()[0]
    ytd_remitted = db.execute(
        "SELECT COALESCE(SUM(amount),0) FROM sda_remittances WHERE strftime('%Y',sent_date)=?",
        (str(year),)
    ).fetchone()[0]

    # Pending fund requests
    pending_count = db.execute("SELECT COUNT(*) FROM fund_requests WHERE status='Pending'").fetchone()[0]
    pending_amount = db.execute("SELECT COALESCE(SUM(amount_requested),0) FROM fund_requests WHERE status='Pending'").fetchone()[0]

    # Recent disbursements
    recent_disbursements = db.execute("""
        SELECT fd.*, d.name as dept_name, d.icon as dept_icon
        FROM fund_disbursements fd
        JOIN departments d ON fd.department_id=d.id
        ORDER BY fd.created_at DESC LIMIT 6
    """).fetchall()

    # Recent remittances
    recent_remittances = db.execute(
        "SELECT * FROM sda_remittances ORDER BY created_at DESC LIMIT 5"
    ).fetchall()

    # Income breakdown YTD
    income_breakdown = db.execute(
        "SELECT donation_type, SUM(amount) total FROM donations "
        "WHERE strftime('%Y',donation_date)=? GROUP BY donation_type ORDER BY total DESC",
        (str(year),)
    ).fetchall()

    db.close()
    return render_template('church/treasury/home.html',
        monthly_income=float(monthly_income),
        ytd_income=float(ytd_income),
        ytd_disbursed=float(ytd_disbursed),
        ytd_remitted=float(ytd_remitted),
        net_balance=float(ytd_income) - float(ytd_disbursed) - float(ytd_remitted),
        pending_count=pending_count,
        pending_amount=float(pending_amount),
        recent_disbursements=recent_disbursements,
        recent_remittances=recent_remittances,
        income_breakdown=income_breakdown,
        year=year, active_page='treasury', **_ctx(user))


# ── FUND REQUESTS ──────────────────────────────────────────────────────────────
@treasury_bp.route('/requests')
@login_required
def fund_requests():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'CHURCH_STAFF', 'CHURCH_BOARD_MEMBER'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))
    status_filter = request.args.get('status', '')

    where = ["fr.year=?"]; params = [year]
    if status_filter: where.append("fr.status=?"); params.append(status_filter)
    w = "WHERE " + " AND ".join(where)

    requests_list = db.execute(f"""
        SELECT fr.*, d.name as dept_name, d.icon as dept_icon,
               u.full_name as requested_by_name
        FROM fund_requests fr
        JOIN departments d ON fr.department_id = d.id
        LEFT JOIN users u ON fr.requested_by_id = u.id
        {w} ORDER BY fr.created_at DESC
    """, params).fetchall()

    total_requested = sum(r['amount_requested'] or 0 for r in requests_list)
    total_approved = sum(r['amount_approved'] or 0 for r in requests_list if r['status'] in ('Approved','Disbursed'))

    db.close()
    return render_template('church/treasury/fund_requests.html',
        requests=requests_list,
        total_requested=total_requested,
        total_approved=total_approved,
        year=year, status_filter=status_filter,
        statuses=['Pending','Under Review','Approved','Rejected','Disbursed'],
        active_page='treasury', **_ctx(user))


@treasury_bp.route('/requests/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_fund_request():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()

    if request.method == 'POST':
        f = request.form
        year = current_app.config.get('CURRENT_YEAR', 2025)
        q = (datetime.now().month - 1) // 3 + 1

        # Auto-number
        count = db.execute("SELECT COUNT(*) FROM fund_requests WHERE year=?", (year,)).fetchone()[0]
        req_num = f"REQ/{year}/{count+1:04d}"

        db.execute("""
            INSERT INTO fund_requests
            (request_number, department_id, requested_by_id, purpose, description,
             amount_requested, category, urgency, quarter, year)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (req_num, int(f.get('department_id')), user['id'],
              f.get('purpose'), f.get('description') or None,
              float(f.get('amount_requested', 0)),
              f.get('category', 'Operations'),
              f.get('urgency', 'Normal'), q, year))
        db.commit()
        rid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        log_action(db, 'CREATE', 'fund_request', rid,
                   f"Fund request: {f.get('purpose')} — KES {f.get('amount_requested')}", user['id'])
        db.close()
        return redirect('/church/treasury/requests')

    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    db.close()
    return render_template('church/treasury/request_form.html',
        departments=departments, categories=FUND_CATEGORIES,
        active_page='treasury', **_ctx(user))


@treasury_bp.route('/requests/<int:rid>/approve', methods=['POST'])
@login_required
@csrf_protect
def approve_request(rid):
    user = get_current_user()
    if not _treasurer_only(user): return redirect('/')
    db = get_db()
    f = request.form
    action = f.get('action')
    if action == 'approve':
        db.execute("""
            UPDATE fund_requests SET status='Approved',
            amount_approved=?, approved_by_id=?, approval_date=?, review_notes=?
            WHERE id=?
        """, (float(f.get('amount_approved', 0)), user['id'],
              datetime.utcnow().isoformat()[:10], f.get('notes') or None, rid))
    elif action == 'reject':
        db.execute("""
            UPDATE fund_requests SET status='Rejected',
            reviewed_by_id=?, review_date=?, review_notes=? WHERE id=?
        """, (user['id'], datetime.utcnow().isoformat()[:10], f.get('notes') or None, rid))
    db.commit()
    log_action(db, 'UPDATE', 'fund_request', rid, f"Request {action}d by treasurer", user['id'])
    db.close()
    return redirect('/church/treasury/requests')


# ── DISBURSEMENTS ──────────────────────────────────────────────────────────────
@treasury_bp.route('/disbursements')
@login_required
def disbursements():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER', 'CHURCH_BOARD_MEMBER'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))

    disbs = db.execute("""
        SELECT fd.*, d.name as dept_name, d.icon as dept_icon,
               fr.purpose as request_purpose, u.full_name as disbursed_by_name
        FROM fund_disbursements fd
        JOIN departments d ON fd.department_id=d.id
        LEFT JOIN fund_requests fr ON fd.request_id=fr.id
        LEFT JOIN users u ON fd.disbursed_by_id=u.id
        WHERE strftime('%Y', fd.disbursement_date)=?
        ORDER BY fd.disbursement_date DESC
    """, (str(year),)).fetchall()

    total = sum(d['amount'] or 0 for d in disbs)
    by_dept = {}
    for d in disbs:
        k = d['dept_name']
        by_dept[k] = by_dept.get(k, 0) + (d['amount'] or 0)

    db.close()
    return render_template('church/treasury/disbursements.html',
        disbursements=disbs, total=total, by_dept=by_dept, year=year,
        active_page='treasury', **_ctx(user))


@treasury_bp.route('/disbursements/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_disbursement():
    user = get_current_user()
    if not _treasurer_only(user): return redirect('/')
    db = get_db()

    if request.method == 'POST':
        f = request.form
        year = current_app.config.get('CURRENT_YEAR', 2025)
        count = db.execute("SELECT COUNT(*) FROM fund_disbursements WHERE strftime('%Y',disbursement_date)=?",
                           (str(year),)).fetchone()[0]
        disb_num = f"DSB/{year}/{count+1:04d}"

        db.execute("""
            INSERT INTO fund_disbursements
            (disbursement_number, request_id, department_id, purpose, amount,
             payment_method, reference_number, recipient_name,
             disbursed_by_id, disbursement_date, notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (disb_num,
              int(f.get('request_id')) if f.get('request_id') else None,
              int(f.get('department_id')), f.get('purpose'),
              float(f.get('amount', 0)), f.get('payment_method', 'Cash'),
              f.get('reference_number') or None, f.get('recipient_name') or None,
              user['id'], f.get('disbursement_date'), f.get('notes') or None))
        db.commit()
        did = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        # Mark request as disbursed
        if f.get('request_id'):
            db.execute("UPDATE fund_requests SET status='Disbursed' WHERE id=?",
                       (int(f.get('request_id')),))
            db.commit()
        log_action(db, 'CREATE', 'disbursement', did,
                   f"Disbursement: KES {f.get('amount')} to {f.get('department_id')}", user['id'])
        db.close()
        return redirect('/church/treasury/disbursements')

    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    approved_requests = db.execute("""
        SELECT fr.*, d.name as dept_name FROM fund_requests fr
        JOIN departments d ON fr.department_id=d.id
        WHERE fr.status='Approved' ORDER BY fr.created_at DESC
    """).fetchall()
    db.close()
    return render_template('church/treasury/disbursement_form.html',
        departments=departments, approved_requests=approved_requests,
        payment_methods=PAYMENT_METHODS,
        active_page='treasury', **_ctx(user))


# ── SDA REMITTANCES ────────────────────────────────────────────────────────────
@treasury_bp.route('/remittances')
@login_required
def remittances():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER', 'CHURCH_BOARD_MEMBER'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))

    remits = db.execute("""
        SELECT sr.*, u.full_name as sent_by_name
        FROM sda_remittances sr
        LEFT JOIN users u ON sr.sent_by_id=u.id
        WHERE strftime('%Y', sr.sent_date)=?
        ORDER BY sr.sent_date DESC
    """, (str(year),)).fetchall()

    total_remitted = sum(r['amount'] or 0 for r in remits)
    by_entity = {}
    for r in remits:
        by_entity[r['recipient_entity']] = by_entity.get(r['recipient_entity'], 0) + (r['amount'] or 0)

    db.close()
    return render_template('church/treasury/remittances.html',
        remittances=remits, total=total_remitted, by_entity=by_entity,
        year=year, active_page='treasury', **_ctx(user))


@treasury_bp.route('/remittances/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_remittance():
    user = get_current_user()
    if not _treasurer_only(user): return redirect('/')
    db = get_db()

    if request.method == 'POST':
        f = request.form
        year = int(f.get('period_year', datetime.now().year))
        month = int(f.get('period_month', datetime.now().month))
        count = db.execute("SELECT COUNT(*) FROM sda_remittances WHERE strftime('%Y',sent_date)=?",
                           (str(year),)).fetchone()[0]
        rem_num = f"REM/{year}/{count+1:04d}"

        db.execute("""
            INSERT INTO sda_remittances
            (remittance_number, remittance_type, recipient_entity, amount,
             period_month, period_year, payment_method, reference_number,
             sent_by_id, sent_date, notes, status)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (rem_num, f.get('remittance_type'), f.get('recipient_entity'),
              float(f.get('amount', 0)), month, year,
              f.get('payment_method', 'Bank Transfer'),
              f.get('reference_number') or None, user['id'],
              f.get('sent_date'), f.get('notes') or None, 'Sent'))
        db.commit()
        rid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        log_action(db, 'CREATE', 'sda_remittance', rid,
                   f"Remittance to {f.get('recipient_entity')}: KES {f.get('amount')}", user['id'])
        db.close()
        return redirect('/church/treasury/remittances')

    db.close()
    return render_template('church/treasury/remittance_form.html',
        remittance_types=REMITTANCE_TYPES, sda_entities=SDA_ENTITIES,
        payment_methods=PAYMENT_METHODS,
        active_page='treasury', **_ctx(user))
