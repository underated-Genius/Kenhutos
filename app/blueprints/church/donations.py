from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from app.utils.validators import validate_amount, validate_name, validate_phone
from app.utils.auth import login_required, get_current_user, user_initials
from app.utils.helpers import (generate_donation_receipt, get_donation_summary,
                                get_monthly_donations)
from datetime import datetime, date

bp = Blueprint('church_donations', __name__, url_prefix='/church/donations')

DONATION_TYPES = [
    'Tithe', 'Combined Budget Offering', 'Local Church Budget',
    'Sabbath School Offering', 'Investment', 'Building Fund',
    'Education Fund', 'Welfare', 'Evangelism', 'Youth Ministry',
    'Special Offering', 'Project Contribution', 'Other'
]
PAYMENT_METHODS = ['Cash', 'M-Pesa', 'Bank Transfer', 'Cheque']


def _ctx(user):
    return {'user': user, 'user_initials': user_initials(user['full_name']),
            'settings': current_app.config}


@bp.route('/')
@login_required
@csrf_protect
def list_donations():
    _u = get_current_user()
    if _u and _u['role'] not in ('SUPER_ADMIN','ADMIN','CHURCH_TREASURER','CHURCH_STAFF'):
        from flask import redirect as _r; return _r('/')
    user = get_current_user()
    now = datetime.now()
    month = int(request.args.get('month', now.month if now.year == current_app.config['CURRENT_YEAR'] else 1))
    year = int(request.args.get('year', current_app.config['CURRENT_YEAR']))
    dtype = request.args.get('dtype', '')
    page = max(1, int(request.args.get('page', 1)))
    per_page = 25

    db = get_db()
    try:
        where = ["strftime('%Y', d.donation_date) = ?", "strftime('%m', d.donation_date) = ?"]
        params = [str(year), f"{month:02d}"]
        if dtype:
            where.append("d.donation_type = ?")
            params.append(dtype)
        w = "WHERE " + " AND ".join(where)

        total = db.execute(f"SELECT COUNT(*) FROM donations d {w}", params).fetchone()[0]
        total_amount = db.execute(f"SELECT COALESCE(SUM(d.amount),0) FROM donations d {w}", params).fetchone()[0]
        donations = db.execute(f"""
            SELECT d.*, m.first_name || ' ' || m.last_name as member_name, m.id as member_id
            FROM donations d LEFT JOIN members m ON d.member_id = m.id
            {w} ORDER BY d.donation_date DESC LIMIT ? OFFSET ?
        """, params + [per_page, (page-1)*per_page]).fetchall()

        totals_by_type = db.execute(f"""
            SELECT donation_type, SUM(amount) as total FROM donations d {w}
            GROUP BY donation_type
        """, params).fetchall()
        grand_total = sum(r['total'] or 0 for r in totals_by_type)
    finally:
        db.close()

    return render_template('church/donations/list.html',
        donations=donations, total=total, page=page,
        total_pages=(total+per_page-1)//per_page,
        total_amount=total_amount,
        month=month, year=year, dtype=dtype,
        donation_types=DONATION_TYPES,
        totals_by_type=totals_by_type, grand_total=grand_total,
        active_page='church_donations', **_ctx(user))


@bp.route('/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_donation():
    user = get_current_user()
    db = get_db()
    try:
        members = db.execute(
            "SELECT * FROM members WHERE membership_status='Active' ORDER BY last_name, first_name"
        ).fetchall()
        if request.method == 'POST':
            f = request.form
            mid = f.get('member_id') or None
            # Validate inputs
            from app.utils.validators import validate_amount, collect_errors
            errs = collect_errors(
                validate_amount(f.get('amount','0')),
            )
            if errs:
                members2 = db.execute("SELECT * FROM members WHERE membership_status='Active' ORDER BY last_name").fetchall()
                db.close()
                return render_template('church/donations/form.html',
                    members=members2, donation_types=DONATION_TYPES,
                    payment_methods=PAYMENT_METHODS, today=date.today().isoformat(),
                    error=errs[0], active_page='church_donations', **_ctx(user)), 422
            db.execute("""
                INSERT INTO donations (receipt_number, member_id, donor_name, donation_type,
                    amount, payment_method, reference_number, donation_date, sabbath_date,
                    is_anonymous, notes, recorded_by_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                generate_donation_receipt(db),
                int(mid) if mid and mid.strip() else None,
                f.get('donor_name') or None,
                f.get('donation_type'),
                float(f.get('amount', 0)),
                f.get('payment_method', 'Cash'),
                f.get('reference_number') or None,
                f.get('donation_date') or date.today().isoformat(),
                f.get('sabbath_date') or None,
                1 if f.get('is_anonymous') else 0,
                f.get('notes') or None,
                user['id']
            ))
            db.commit()
            return redirect('/church/donations')
    finally:
        db.close()

    return render_template('church/donations/form.html',
        members=members, donation_types=DONATION_TYPES,
        payment_methods=PAYMENT_METHODS,
        today=date.today().isoformat(),
        active_page='church_donations', **_ctx(user))


@bp.route('/report')
@login_required
@csrf_protect
def report():
    user = get_current_user()
    year = int(request.args.get('year', datetime.now().year))
    db = get_db()
    try:
        monthly = get_monthly_donations(db, year)
        summary = get_donation_summary(db, year=year)
    finally:
        db.close()

    return render_template('church/donations/report.html',
        year=year, monthly=monthly, summary=summary,
        donation_types=DONATION_TYPES,
        active_page='church_report', **_ctx(user))
