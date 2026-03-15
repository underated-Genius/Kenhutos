from sqlite3 import IntegrityError
from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from app.utils.auth import login_required, get_current_user, user_initials
from datetime import datetime, date

# ─── EVENTS ────────────────────────────────────────────────────────────────────
events_bp = Blueprint('church_events', __name__, url_prefix='/church/events')

EVENT_TYPES = [
    'Sabbath Service', 'Prayer Meeting', 'Church Board Meeting',
    'Department Meeting', 'Evangelistic Campaign', 'Fundraising',
    'Community Outreach', 'Baptism Service', 'Communion Service',
    'Pathfinder Activity', 'Adventurer Activity', 'Youth Rally',
    'Seminar', 'Special Program'
]

def _ctx(user):
    return {'user': user, 'user_initials': user_initials(user['full_name']),
            'settings': current_app.config}

@events_bp.route('/')
@login_required
@csrf_protect
def list_events():
    user = get_current_user()
    status_filter = request.args.get('status', '')
    type_filter = request.args.get('etype', '')
    db = get_db()
    try:
        where, params = [], []
        if status_filter:
            where.append("status = ?"); params.append(status_filter)
        if type_filter:
            where.append("event_type = ?"); params.append(type_filter)
        w = ("WHERE " + " AND ".join(where)) if where else ""
        events = db.execute(f"SELECT * FROM events {w} ORDER BY start_date DESC", params).fetchall()
    finally:
        db.close()
    return render_template('church/events/list.html',
        events=events, event_types=EVENT_TYPES,
        status_filter=status_filter, type_filter=type_filter,
        active_page='church_events', **_ctx(user))

@events_bp.route('/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_event():
    user = get_current_user()
    db = get_db()
    try:
        if request.method == 'POST':
            f = request.form
            db.execute("""
                INSERT INTO events (title, event_type, description, start_date, end_date,
                    venue, preacher, theme, scripture, organizer, expected_attendance, notes,
                    created_by_id, status)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'Upcoming')
            """, (
                f.get('title'), f.get('event_type'), f.get('description') or None,
                f.get('start_date'), f.get('end_date') or None,
                f.get('venue') or None, f.get('preacher') or None,
                f.get('theme') or None, f.get('scripture') or None,
                f.get('organizer') or None,
                int(f.get('expected_attendance')) if f.get('expected_attendance') else None,
                f.get('notes') or None, user['id']
            ))
            db.commit()
            eid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            return redirect(f'/church/events/{eid}')
    finally:
        db.close()
    now = datetime.now().strftime("%Y-%m-%dT%H:%M")
    return render_template('church/events/form.html',
        event=None, event_types=EVENT_TYPES, today=now,
        active_page='church_events', **_ctx(user))

@events_bp.route('/<int:eid>')
@login_required
@csrf_protect
def detail(eid):
    user = get_current_user()
    db = get_db()
    try:
        event = db.execute("SELECT * FROM events WHERE id=?", (eid,)).fetchone()
        if not event: return redirect('/church/events')
        attendances = db.execute("""
            SELECT ea.*, m.first_name || ' ' || m.last_name as member_name
            FROM event_attendances ea LEFT JOIN members m ON ea.member_id = m.id
            WHERE ea.event_id = ?
        """, (eid,)).fetchall()
        members = db.execute(
            "SELECT * FROM members WHERE membership_status='Active' ORDER BY last_name"
        ).fetchall()
    finally:
        db.close()
    return render_template('church/events/detail.html',
        event=event, attendances=attendances, members=members,
        active_page='church_events', **_ctx(user))

@events_bp.route('/<int:eid>/attendance', methods=['POST'])
@login_required
@csrf_protect
def add_attendance(eid):
    f = request.form
    db = get_db()
    try:
        mid = f.get('member_id') or None
        db.execute("""
            INSERT INTO event_attendances (event_id, member_id, visitor_name, visitor_phone)
            VALUES (?,?,?,?)
        """, (eid, int(mid) if mid and mid.strip() else None,
              f.get('visitor_name') or None, f.get('visitor_phone') or None))
        db.commit()
    finally:
        db.close()
    return redirect(f'/church/events/{eid}')

@events_bp.route('/<int:eid>/complete', methods=['POST'])
@login_required
@csrf_protect
def complete_event(eid):
    f = request.form
    db = get_db()
    try:
        att = int(f.get('actual_attendance')) if f.get('actual_attendance') else None
        db.execute("""
            UPDATE events SET status='Completed', actual_attendance=?, report=?
            WHERE id=?
        """, (att, f.get('report') or None, eid))
        db.commit()
    finally:
        db.close()
    return redirect(f'/church/events/{eid}')


# ─── DEPARTMENTS ────────────────────────────────────────────────────────────────
depts_bp = Blueprint('church_departments', __name__, url_prefix='/church/departments')

@depts_bp.route('/')
@login_required
@csrf_protect
def list_depts():
    user = get_current_user()
    db = get_db()
    try:
        depts = db.execute("SELECT * FROM departments WHERE is_active=1 ORDER BY name").fetchall()
        dept_data = []
        for d in depts:
            cnt = db.execute(
                "SELECT COUNT(*) FROM department_memberships WHERE department_id=? AND is_active=1",
                (d['id'],)
            ).fetchone()[0]
            dept_data.append({'dept': d, 'member_count': cnt})
    finally:
        db.close()
    return render_template('church/departments/list.html',
        dept_data=dept_data, active_page='church_departments', **_ctx(user))

@depts_bp.route('/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_dept():
    user = get_current_user()
    db = get_db()
    try:
        if request.method == 'POST':
            f = request.form
            dept_name = (f.get('name') or '').strip()
            if not dept_name:
                return render_template('church/departments/form.html',
                    department=None, error='Department name is required.',
                    active_page='church_departments', **_ctx(user)), 422
            # Check for duplicate
            existing = db.execute("SELECT id FROM departments WHERE name=?", (dept_name,)).fetchone()
            if existing:
                return render_template('church/departments/form.html',
                    department=None, error=f'A department named "{dept_name}" already exists.',
                    active_page='church_departments', **_ctx(user)), 422
            db.execute("""
                INSERT INTO departments (name, code, description, meeting_schedule, meeting_venue, icon)
                VALUES (?,?,?,?,?,?)
            """, (dept_name, f.get('code') or None, f.get('description') or None,
                  f.get('meeting_schedule') or None, f.get('meeting_venue') or None,
                  f.get('icon') or '🏛️'))
            db.commit()
            did = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            return redirect(f'/church/departments/{did}')
    finally:
        db.close()
    return render_template('church/departments/form.html',
        department=None, active_page='church_departments', **_ctx(user))

@depts_bp.route('/<int:did>')
@login_required
@csrf_protect
def detail(did):
    user = get_current_user()
    db = get_db()
    try:
        dept = db.execute("SELECT * FROM departments WHERE id=?", (did,)).fetchone()
        if not dept: return redirect('/church/departments')
        memberships = db.execute("""
            SELECT dm.*, m.first_name || ' ' || m.last_name as member_name,
                   m.phone as member_phone, m.id as member_id
            FROM department_memberships dm
            JOIN members m ON dm.member_id = m.id
            WHERE dm.department_id=? AND dm.is_active=1
        """, (did,)).fetchall()
        activities = db.execute("""
            SELECT * FROM department_activities WHERE department_id=?
            ORDER BY date DESC LIMIT 15
        """, (did,)).fetchall()
    finally:
        db.close()
    return render_template('church/departments/detail.html',
        dept=dept, memberships=memberships, activities=activities,
        active_page='church_departments', **_ctx(user))

@depts_bp.route('/<int:did>/activity', methods=['POST'])
@login_required
@csrf_protect
def add_activity(did):
    f = request.form
    db = get_db()
    try:
        db.execute("""
            INSERT INTO department_activities
                (department_id, title, description, date, time, venue, budget, report, status)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (did, f.get('title'), f.get('description') or None,
              f.get('date_str'), f.get('time') or None,
              f.get('venue') or None,
              float(f.get('budget')) if f.get('budget') else None,
              f.get('report') or None,
              f.get('status', 'Planned')))
        db.commit()
    finally:
        db.close()
    return redirect(f'/church/departments/{did}')
