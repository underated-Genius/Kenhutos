from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.csrf import csrf_protect
from app.utils.validators import validate_name, validate_phone, collect_errors
from app.utils.audit import log_action
from app.utils.auth import login_required, get_current_user, user_initials
from app.utils.helpers import generate_member_number, format_date_ke
from datetime import datetime, date

bp = Blueprint('church_members', __name__, url_prefix='/church/members')

STATUSES = ['Active', 'Inactive', 'Transferred In', 'Transferred Out',
            'Missing', 'Deceased', 'Disfellowshipped', 'Restored']
MARITAL = ['Single', 'Married', 'Divorced', 'Widowed']


def _ctx(user):
    return {
        'user': user,
        'user_initials': user_initials(user['full_name']),
        'settings': current_app.config
    }


@bp.route('/')
@login_required
def list_members():
    user = get_current_user()
    search = request.args.get('search', '').strip()
    status_filter = request.args.get('status', '')
    page = max(1, int(request.args.get('page', 1)))
    per_page = 20

    db = get_db()
    try:
        where, params = [], []
        if search:
            where.append("(m.first_name || ' ' || m.last_name LIKE ? OR m.member_number LIKE ? OR m.phone LIKE ?)")
            params += [f'%{search}%', f'%{search}%', f'%{search}%']
        if status_filter:
            where.append("m.membership_status = ?")
            params.append(status_filter)
        w = ("WHERE " + " AND ".join(where)) if where else ""

        total = db.execute(f"SELECT COUNT(*) FROM members m {w}", params).fetchone()[0]
        members = db.execute(
            f"""SELECT m.*,
                (SELECT GROUP_CONCAT(d.name, ', ')
                 FROM department_memberships dm
                 JOIN departments d ON dm.department_id = d.id
                 WHERE dm.member_id = m.id AND dm.is_active = 1 LIMIT 3) as dept_names
                FROM members m {w}
                ORDER BY m.last_name, m.first_name
                LIMIT ? OFFSET ?""",
            params + [per_page, (page - 1) * per_page]
        ).fetchall()
    finally:
        db.close()

    return render_template('church/members/list.html',
        members=members, total=total, page=page,
        total_pages=(total + per_page - 1) // per_page,
        search=search, status_filter=status_filter,
        statuses=STATUSES, active_page='church_members', **_ctx(user))


@bp.route('/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_member():
    user = get_current_user()
    db = get_db()
    try:
        departments = db.execute("SELECT * FROM departments WHERE is_active = 1 ORDER BY name").fetchall()
        if request.method == 'POST':
            f = request.form
            member_num = generate_member_number(db)
            db.execute("""
                INSERT INTO members (member_number, first_name, middle_name, last_name,
                    date_of_birth, gender, marital_status, phone, email, address,
                    id_number, occupation, baptism_date, baptism_church,
                    membership_date, membership_status, previous_church,
                    spiritual_gifts, ministry_interests,
                    next_of_kin, next_of_kin_phone, next_of_kin_relation, notes)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                member_num,
                f.get('first_name', '').strip(),
                f.get('middle_name', '').strip() or None,
                f.get('last_name', '').strip(),
                f.get('date_of_birth') or None,
                f.get('gender') or None,
                f.get('marital_status', 'Single'),
                f.get('phone') or None,
                f.get('email') or None,
                f.get('address') or None,
                f.get('id_number') or None,
                f.get('occupation') or None,
                f.get('baptism_date') or None,
                f.get('baptism_church') or None,
                f.get('membership_date') or date.today().isoformat(),
                f.get('membership_status', 'Active'),
                f.get('previous_church') or None,
                f.get('spiritual_gifts') or None,
                f.get('ministry_interests') or None,
                f.get('next_of_kin') or None,
                f.get('next_of_kin_phone') or None,
                f.get('next_of_kin_relation') or None,
                f.get('notes') or None,
            ))
            db.commit()
            member_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            log_action(db, 'CREATE', 'member', member_id,
                       f"Created member: {f.get('first_name','')} {f.get('last_name','')}", user['id'])
            return redirect(f'/church/members/{member_id}')
    finally:
        db.close()

    return render_template('church/members/form.html',
        member=None, departments=departments,
        statuses=STATUSES, marital_statuses=MARITAL,
        active_page='church_members', **_ctx(user))


@bp.route('/<int:mid>')
@login_required
def detail(mid):
    user = get_current_user()
    db = get_db()
    try:
        member = db.execute("SELECT * FROM members WHERE id = ?", (mid,)).fetchone()
        if not member:
            return redirect('/church/members')
        dept_memberships = db.execute("""
            SELECT dm.*, d.name as dept_name, d.icon as dept_icon
            FROM department_memberships dm
            JOIN departments d ON dm.department_id = d.id
            WHERE dm.member_id = ? AND dm.is_active = 1
        """, (mid,)).fetchall()
        departments = db.execute("SELECT * FROM departments WHERE is_active=1 ORDER BY name").fetchall()
        donations = db.execute(
            "SELECT * FROM donations WHERE member_id = ? ORDER BY donation_date DESC LIMIT 10",
            (mid,)
        ).fetchall()
        total_donated = db.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM donations WHERE member_id = ?", (mid,)
        ).fetchone()[0]
    finally:
        db.close()

    return render_template('church/members/detail.html',
        member=member, dept_memberships=dept_memberships,
        departments=departments, donations=donations,
        total_donated=total_donated,
        dept_roles=['Director', 'Assistant Director', 'Secretary', 'Treasurer', 'Leader', 'Member'],
        active_page='church_members', **_ctx(user))


@bp.route('/<int:mid>/edit', methods=['GET', 'POST'])
@login_required
@csrf_protect
def edit_member(mid):
    user = get_current_user()
    db = get_db()
    try:
        member = db.execute("SELECT * FROM members WHERE id = ?", (mid,)).fetchone()
        if not member:
            return redirect('/church/members')
        departments = db.execute("SELECT * FROM departments WHERE is_active=1 ORDER BY name").fetchall()
        if request.method == 'POST':
            f = request.form
            db.execute("""
                UPDATE members SET first_name=?, middle_name=?, last_name=?,
                    date_of_birth=?, gender=?, marital_status=?, phone=?, email=?,
                    address=?, id_number=?, occupation=?, baptism_date=?,
                    baptism_church=?, membership_date=?, membership_status=?,
                    previous_church=?, spiritual_gifts=?, ministry_interests=?,
                    next_of_kin=?, next_of_kin_phone=?, next_of_kin_relation=?,
                    notes=?, updated_at=?
                WHERE id=?
            """, (
                f.get('first_name', '').strip(), f.get('middle_name') or None,
                f.get('last_name', '').strip(), f.get('date_of_birth') or None,
                f.get('gender') or None, f.get('marital_status', 'Single'),
                f.get('phone') or None, f.get('email') or None,
                f.get('address') or None, f.get('id_number') or None,
                f.get('occupation') or None, f.get('baptism_date') or None,
                f.get('baptism_church') or None, f.get('membership_date') or None,
                f.get('membership_status', 'Active'), f.get('previous_church') or None,
                f.get('spiritual_gifts') or None, f.get('ministry_interests') or None,
                f.get('next_of_kin') or None, f.get('next_of_kin_phone') or None,
                f.get('next_of_kin_relation') or None, f.get('notes') or None,
                datetime.utcnow().isoformat(), mid
            ))
            db.commit()
            log_action(db, 'UPDATE', 'member', mid,
                       f"Updated member #{mid}", user['id'])
            return redirect(f'/church/members/{mid}')
    finally:
        db.close()

    return render_template('church/members/form.html',
        member=member, departments=departments,
        statuses=STATUSES, marital_statuses=MARITAL,
        active_page='church_members', **_ctx(user))


@bp.route('/<int:mid>/add-department', methods=['POST'])
@login_required
@csrf_protect
def add_department(mid):
    f = request.form
    db = get_db()
    try:
        existing = db.execute(
            "SELECT id FROM department_memberships WHERE member_id=? AND department_id=? AND is_active=1",
            (mid, f.get('department_id'))
        ).fetchone()
        if not existing:
            db.execute("""
                INSERT INTO department_memberships (member_id, department_id, role, joined_date)
                VALUES (?, ?, ?, ?)
            """, (mid, f.get('department_id'), f.get('role', 'Member'),
                  f.get('joined_date') or date.today().isoformat()))
            db.commit()
    finally:
        db.close()
    return redirect(f'/church/members/{mid}')
