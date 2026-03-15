from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from app.utils.auth import (login_required, admin_required, get_current_user,
                             user_initials, hash_password)

bp = Blueprint('admin', __name__, url_prefix='/admin')
ROLES = ['ADMIN','CHURCH_TREASURER','CHURCH_STAFF','SCHOOL_BURSAR','SCHOOL_HEAD','TEACHER','PARENT','MEMBER']

def _ctx(user):
    return {'user': user, 'user_initials': user_initials(user['full_name']),
            'settings': current_app.config}

@bp.route('/users')
@admin_required
@csrf_protect
def users():
    user = get_current_user()
    db = get_db()
    try:
        all_users = db.execute("SELECT * FROM users ORDER BY full_name").fetchall()
    finally:
        db.close()
    return render_template('dashboard/users.html',
        users=all_users, roles=ROLES,
        active_page='admin_users', **_ctx(user))

@bp.route('/users/new', methods=['POST'])
@admin_required
@csrf_protect
def create_user():
    f = request.form
    db = get_db()
    try:
        uname = f.get('username','').strip().lower()
        existing = db.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()
        if not existing:
            db.execute("""
                INSERT INTO users (username, full_name, email, phone, role, password_hash)
                VALUES (?,?,?,?,?,?)
            """, (uname, f.get('full_name','').strip(),
                  f.get('email') or None, f.get('phone') or None,
                  f.get('role','MEMBER'),
                  hash_password(f.get('password',''))))
            db.commit()
            new_uid = db.execute('SELECT last_insert_rowid()').fetchone()[0]
            curr = get_current_user()
            log_action(db, 'CREATE', 'user', new_uid,
                       f"Created user: {uname} ({f.get('role','MEMBER')})", curr['id'] if curr else None)
    finally:
        db.close()
    return redirect('/admin/users')

@bp.route('/users/<int:uid>/toggle', methods=['POST'])
@admin_required
@csrf_protect
def toggle_user(uid):
    user = get_current_user()
    if uid == user['id']:
        return redirect('/admin/users')
    db = get_db()
    try:
        target = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if target:
            db.execute("UPDATE users SET is_active=? WHERE id=?",
                       (0 if target['is_active'] else 1, uid))
            db.commit()
            new_uid = db.execute('SELECT last_insert_rowid()').fetchone()[0]
            curr = get_current_user()
            log_action(db, 'CREATE', 'user', new_uid,
                       f"Created user: {uname} ({f.get('role','MEMBER')})", curr['id'] if curr else None)
    finally:
        db.close()
    return redirect('/admin/users')

@bp.route('/users/<int:uid>/reset-password', methods=['POST'])
@admin_required
@csrf_protect
def reset_password(uid):
    f = request.form
    new_pwd = f.get('new_password','')
    if len(new_pwd) >= 8:
        db = get_db()
        try:
            db.execute("UPDATE users SET password_hash=? WHERE id=?",
                       (hash_password(new_pwd), uid))
            db.commit()
            log_action(db, 'UPDATE', 'user', uid, f'Password reset for user #{uid}', user['id'])
        finally:
            db.close()
    return redirect('/admin/users')


@bp.route('/registrations')
@admin_required
def registrations():
    user = get_current_user()
    db = get_db()
    status_filter = request.args.get('status', 'Pending')
    reqs = db.execute(
        "SELECT * FROM registration_requests WHERE status=? ORDER BY submitted_at DESC",
        (status_filter,)
    ).fetchall()
    db.close()
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return render_template('admin/registrations.html',
        user=user, user_initials=initials,
        requests=reqs, status_filter=status_filter,
        statuses=['Pending','Approved','Rejected'],
        active_page='registrations')


@bp.route('/registrations/<int:rid>/review', methods=['POST'])
@admin_required
@csrf_protect
def review_registration(rid):
    user = get_current_user()
    from app.utils.auth import hash_password
    from datetime import datetime
    import secrets as _sec
    db = get_db()
    f = request.form
    action = f.get('action')
    reg = db.execute("SELECT * FROM registration_requests WHERE id=?", (rid,)).fetchone()
    if not reg:
        db.close()
        return redirect('/admin/registrations')

    if action == 'approve':
        # Create member record
        from app.utils.helpers import generate_member_number
        mem_count = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        mem_num = f"KH-{(mem_count+1):05d}"
        db.execute("""
            INSERT INTO members (member_number, first_name, last_name, phone, email,
                gender, date_of_birth, address, membership_status, membership_date,
                baptism_date)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (mem_num, reg['first_name'], reg['last_name'], reg['phone'],
              reg.get('email'), reg.get('gender'), reg.get('date_of_birth'),
              reg.get('address'), 'Active', datetime.now().isoformat()[:10],
              reg.get('baptism_date')))
        db.commit()
        member_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        db.execute("""
            UPDATE registration_requests SET status='Approved',
            reviewed_by_id=?, review_date=?, review_notes=?, created_member_id=?
            WHERE id=?
        """, (user['id'], datetime.now().isoformat()[:10],
              f.get('notes') or None, member_id, rid))
        db.commit()

    elif action == 'reject':
        db.execute("""
            UPDATE registration_requests SET status='Rejected',
            reviewed_by_id=?, review_date=?, review_notes=? WHERE id=?
        """, (user['id'], datetime.now().isoformat()[:10],
              f.get('notes') or None, rid))
        db.commit()

    db.close()
    return redirect('/admin/registrations')


# ── USER PERMISSIONS MANAGEMENT (Super Admin only) ────────────────────────────
@bp.route('/users/<int:uid>/permissions', methods=['GET', 'POST'])
def user_permissions(uid):
    from flask import render_template, request, redirect
    from app.utils.auth import get_current_user
    from app.database import get_db_wrapped as get_db
    from app.utils.permissions import PERMISSIONS, ROLE_DEFAULT_PERMISSIONS, get_user_permissions
    from app.utils.csrf import csrf_protect

    user = get_current_user()
    if not user or user['role'] != 'SUPER_ADMIN':
        return redirect('/')

    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not target:
        db.close(); return redirect('/admin/users')

    if request.method == 'POST':
        # Collect submitted checkboxes
        all_perms = [p for group in PERMISSIONS.values() for p, _ in group]
        submitted = set(request.form.getlist('permissions'))

        # Replace all permissions for this user
        db.execute("DELETE FROM user_permissions WHERE user_id=?", (uid,))
        role_defaults = set(ROLE_DEFAULT_PERMISSIONS.get(target['role'], []))

        for perm in submitted:
            if perm not in role_defaults:
                # Only store extras (not defaults — those come from the role)
                db.execute(
                    "INSERT OR IGNORE INTO user_permissions (user_id, permission, granted_by_id) VALUES (?,?,?)",
                    (uid, perm, user['id'])
                )
        # Store explicit revocations (default perms that were unchecked)
        for perm in role_defaults:
            if perm not in submitted:
                db.execute(
                    "INSERT OR IGNORE INTO user_permissions (user_id, permission, granted_by_id) VALUES (?,?,?)",
                    (uid, f'-{perm}', user['id'])  # '-' prefix = revoke
                )
        db.commit()
        db.close()
        return redirect(f'/admin/users/{uid}/permissions?saved=1')

    effective = get_user_permissions(db, uid, target['role'])
    role_defaults = set(ROLE_DEFAULT_PERMISSIONS.get(target['role'], []))
    extra_grants = set(r['permission'] for r in db.execute(
        "SELECT permission FROM user_permissions WHERE user_id=? AND permission NOT LIKE '-%'", (uid,)
    ).fetchall())

    db.close()
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return render_template('admin/user_permissions.html',
        user=user, user_initials=initials,
        target=target,
        permissions=PERMISSIONS,
        effective=effective,
        role_defaults=role_defaults,
        extra_grants=extra_grants,
        saved=request.args.get('saved'),
        active_page='admin_users')


@bp.route('/users/new', methods=['GET', 'POST'])
def new_user():
    from flask import render_template, request, redirect
    from app.utils.auth import get_current_user, hash_password
    from app.database import get_db_wrapped as get_db
    from app.utils.validators import validate_password
    from app.utils.csrf import csrf_protect

    user = get_current_user()
    if not user or user['role'] not in ('SUPER_ADMIN', 'ADMIN'):
        return redirect('/')

    ROLES = [
        'ADMIN','CHURCH_TREASURER','CHURCH_BOARD_MEMBER','DEVELOPMENT_OFFICER',
        'CHURCH_STAFF','SCHOOL_BURSAR','SCHOOL_HEAD','TEACHER','PARENT','MEMBER'
    ]
    if user['role'] == 'SUPER_ADMIN':
        ROLES = ['SUPER_ADMIN'] + ROLES

    db = get_db()
    error = None

    if request.method == 'POST':
        f = request.form
        uname = f.get('username','').strip()
        pwd = f.get('password','')
        ok, msg = validate_password(pwd)
        if not ok:
            error = msg
        elif db.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone():
            error = f"Username '{uname}' already exists."
        else:
            db.execute(
                "INSERT INTO users (username, full_name, email, role, password_hash) VALUES (?,?,?,?,?)",
                (uname, f.get('full_name','').strip(), f.get('email') or None,
                 f.get('role','MEMBER'), hash_password(pwd))
            )
            db.commit()
            db.close()
            return redirect('/admin/users')

    db.close()
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return render_template('admin/user_form.html',
        user=user, user_initials=initials,
        roles=ROLES, error=error,
        active_page='admin_users')
