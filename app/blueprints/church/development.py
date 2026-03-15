"""
KenHut OS — Development Department Blueprint
Manages all church and school development projects: construction, land acquisition,
asset purchase, school expansion. Reports to the Church Board.
"""
from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.auth import login_required, get_current_user
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from datetime import datetime

dev_bp = Blueprint('development', __name__, url_prefix='/church/development')

PROJECT_TYPES = [
    'Construction', 'Renovation', 'Land Acquisition',
    'Equipment Purchase', 'School Development', 'Furniture',
    'Technology / ICT', 'Vehicle', 'Borehole / Water', 'Other'
]
PROJECT_STATUSES = ['Planning', 'Fundraising', 'In Progress', 'Completed', 'On Hold', 'Cancelled']
EXPENSE_CATEGORIES = [
    'Materials / Building Supplies', 'Labour / Construction',
    'Professional Fees (Architect, Engineer)', 'Land / Survey',
    'Equipment / Machinery', 'Transport / Logistics',
    'Legal / Registration', 'Miscellaneous'
]


def _ctx(user):
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return {'user': user, 'user_initials': initials}


# ── PROJECTS LIST ──────────────────────────────────────────────────────────────
@dev_bp.route('/')
@login_required
def projects():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'DEVELOPMENT_OFFICER', 'CHURCH_BOARD_MEMBER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()
    status_filter = request.args.get('status', '')
    where = []; params = []
    if status_filter: where.append("status=?"); params.append(status_filter)
    w = ("WHERE " + " AND ".join(where)) if where else ""

    project_list = db.execute(
        f"SELECT dp.*, m.first_name||' '||m.last_name as manager_name "
        f"FROM development_projects dp "
        f"LEFT JOIN members m ON dp.project_manager_id=m.id "
        f"{w} ORDER BY dp.status, dp.created_at DESC",
        params
    ).fetchall()

    # Summary stats
    total_budget = sum(p['total_budget'] or 0 for p in project_list)
    total_raised = sum(p['amount_raised'] or 0 for p in project_list)
    total_spent = sum(p['amount_spent'] or 0 for p in project_list)
    active_count = sum(1 for p in project_list if p['status'] in ('In Progress', 'Fundraising'))

    db.close()
    return render_template('church/development/projects.html',
        projects=project_list, statuses=PROJECT_STATUSES,
        total_budget=total_budget, total_raised=total_raised,
        total_spent=total_spent, active_count=active_count,
        status_filter=status_filter,
        active_page='development', **_ctx(user))


@dev_bp.route('/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_project():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'DEVELOPMENT_OFFICER', 'CHURCH_TREASURER'):
        return redirect('/')
    db = get_db()

    if request.method == 'POST':
        f = request.form
        year = current_app.config.get('CURRENT_YEAR', 2025)
        count = db.execute("SELECT COUNT(*) FROM development_projects").fetchone()[0]
        proj_num = f"DEV/{year}/{count+1:04d}"

        db.execute("""
            INSERT INTO development_projects
            (project_number, title, project_type, domain, description,
             total_budget, start_date, target_completion, status,
             project_manager_id, location, contractor, notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (proj_num, f.get('title'), f.get('project_type'),
              f.get('domain', 'Church'), f.get('description') or None,
              float(f.get('total_budget', 0)) if f.get('total_budget') else None,
              f.get('start_date') or None, f.get('target_completion') or None,
              f.get('status', 'Planning'),
              int(f.get('project_manager_id')) if f.get('project_manager_id') else None,
              f.get('location') or None, f.get('contractor') or None,
              f.get('notes') or None))
        db.commit()
        pid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        log_action(db, 'CREATE', 'development_project', pid,
                   f"Project created: {f.get('title')}", user['id'])
        db.close()
        return redirect(f'/church/development/{pid}')

    members = db.execute(
        "SELECT * FROM members WHERE membership_status='Active' ORDER BY last_name, first_name"
    ).fetchall()
    db.close()
    return render_template('church/development/project_form.html',
        project=None, members=members,
        project_types=PROJECT_TYPES, statuses=PROJECT_STATUSES,
        active_page='development', **_ctx(user))


@dev_bp.route('/<int:pid>')
@login_required
def project_detail(pid):
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'DEVELOPMENT_OFFICER', 'CHURCH_BOARD_MEMBER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()
    project = db.execute(
        "SELECT dp.*, m.first_name||' '||m.last_name as manager_name "
        "FROM development_projects dp LEFT JOIN members m ON dp.project_manager_id=m.id "
        "WHERE dp.id=?", (pid,)
    ).fetchone()
    if not project:
        db.close(); return redirect('/church/development/')

    expenses = db.execute(
        "SELECT de.*, u.full_name as approved_by_name FROM development_expenses de "
        "LEFT JOIN users u ON de.approved_by_id=u.id WHERE de.project_id=? ORDER BY de.expense_date DESC",
        (pid,)
    ).fetchall()
    contributions = db.execute(
        "SELECT dc.*, m.first_name||' '||m.last_name as member_name FROM development_contributions dc "
        "LEFT JOIN members m ON dc.member_id=m.id WHERE dc.project_id=? ORDER BY dc.contribution_date DESC",
        (pid,)
    ).fetchall()

    total_expenses = sum(e['amount'] or 0 for e in expenses)
    total_contributions = sum(c['amount'] or 0 for c in contributions)

    db.close()
    return render_template('church/development/project_detail.html',
        project=project, expenses=expenses, contributions=contributions,
        total_expenses=total_expenses, total_contributions=total_contributions,
        expense_categories=EXPENSE_CATEGORIES,
        can_edit=user['role'] in ('SUPER_ADMIN','ADMIN','DEVELOPMENT_OFFICER','CHURCH_TREASURER'),
        active_page='development', **_ctx(user))


@dev_bp.route('/<int:pid>/expense', methods=['POST'])
@login_required
@csrf_protect
def add_expense(pid):
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'DEVELOPMENT_OFFICER', 'CHURCH_TREASURER'):
        return redirect('/')
    db = get_db()
    f = request.form
    amount = float(f.get('amount', 0))
    db.execute("""
        INSERT INTO development_expenses
        (project_id, category, description, amount, vendor_name,
         payment_method, reference_number, expense_date,
         approved_by_id, paid_by_id, notes)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, (pid, f.get('category'), f.get('description'), amount,
          f.get('vendor_name') or None, f.get('payment_method', 'Bank Transfer'),
          f.get('reference_number') or None, f.get('expense_date'),
          user['id'], user['id'], f.get('notes') or None))
    # Update project spent amount
    db.execute("UPDATE development_projects SET amount_spent=amount_spent+? WHERE id=?", (amount, pid))
    db.commit()
    db.close()
    return redirect(f'/church/development/{pid}')


@dev_bp.route('/<int:pid>/contribution', methods=['POST'])
@login_required
@csrf_protect
def add_contribution(pid):
    user = get_current_user()
    db = get_db()
    f = request.form
    amount = float(f.get('amount', 0))
    db.execute("""
        INSERT INTO development_contributions
        (project_id, contributor_type, member_id, contributor_name,
         amount, payment_method, reference_number, contribution_date, recorded_by_id, notes)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """, (pid, f.get('contributor_type', 'Member'),
          int(f.get('member_id')) if f.get('member_id') else None,
          f.get('contributor_name') or None,
          amount, f.get('payment_method', 'M-Pesa'),
          f.get('reference_number') or None, f.get('contribution_date'),
          user['id'], f.get('notes') or None))
    db.execute("UPDATE development_projects SET amount_raised=amount_raised+? WHERE id=?", (amount, pid))
    db.commit()
    db.close()
    return redirect(f'/church/development/{pid}')


@dev_bp.route('/<int:pid>/status', methods=['POST'])
@login_required
@csrf_protect
def update_status(pid):
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'DEVELOPMENT_OFFICER', 'CHURCH_TREASURER'):
        return redirect('/')
    db = get_db()
    f = request.form
    completion = f.get('actual_completion') if f.get('status') == 'Completed' else None
    db.execute(
        "UPDATE development_projects SET status=?, actual_completion=?, notes=? WHERE id=?",
        (f.get('status'), completion, f.get('notes') or None, pid)
    )
    db.commit()
    db.close()
    return redirect(f'/church/development/{pid}')
