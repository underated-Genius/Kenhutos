"""
KenHut OS — Church Board Blueprint
Manages church board composition, quarterly meetings, resolutions, and board reports.
The board = Pastor + Elders + Department Heads + Deacons + Treasurer
"""
from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.auth import login_required, get_current_user
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from datetime import datetime

board_bp = Blueprint('board', __name__, url_prefix='/church/board')

BOARD_POSITIONS = [
    'Pastor', 'Elder', 'Head Elder', 'Church Clerk / Secretary',
    'Church Treasurer', 'Personal Ministries Leader', 'Sabbath School Superintendent',
    'Youth Leader (AY)', 'Children\'s Ministries Leader', 'Women\'s Ministries Leader',
    'Men\'s Ministries Leader', 'Pathfinder Director', 'Adventurer Director',
    'Head Deacon', 'Deacon', 'Head Deaconess', 'Deaconess',
    'Health Ministries Leader', 'Music Director', 'Communication Director',
    'Stewardship Leader', 'Education Department Leader', 'Development Officer',
    'School Principal', 'Board Member (Lay)'
]

MEETING_TYPES = ['Quarterly Board', 'Annual Business', 'Special', 'Extraordinary']

QUARTERS = {1: 'Q1 (Jan–Mar)', 2: 'Q2 (Apr–Jun)', 3: 'Q3 (Jul–Sep)', 4: 'Q4 (Oct–Dec)'}


def _ctx(user):
    initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
    return {'user': user, 'user_initials': initials}


def _can_manage(role):
    return role in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER', 'CHURCH_STAFF')


# ── BOARD COMPOSITION ──────────────────────────────────────────────────────────
@board_bp.route('/')
@login_required
def board_home():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'CHURCH_BOARD_MEMBER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))

    board_members = db.execute("""
        SELECT cb.*, m.first_name, m.last_name, m.phone, m.member_number,
               d.name as dept_name, d.icon as dept_icon
        FROM church_board cb
        JOIN members m ON cb.member_id = m.id
        LEFT JOIN departments d ON cb.department_id = d.id
        WHERE cb.is_active = 1
        ORDER BY cb.position
    """).fetchall()

    upcoming_meetings = db.execute("""
        SELECT * FROM board_meetings
        WHERE year >= ? AND status IN ('Planned','Completed')
        ORDER BY meeting_date DESC LIMIT 8
    """, (year,)).fetchall()

    # Pending resolutions
    pending_resolutions = db.execute("""
        SELECT br.*, bm.meeting_date, bm.title as meeting_title,
               m.first_name || ' ' || m.last_name as responsible_name
        FROM board_resolutions br
        JOIN board_meetings bm ON br.meeting_id = bm.id
        LEFT JOIN members m ON br.responsible_id = m.id
        WHERE br.status = 'Passed' AND br.completion_date IS NULL
        AND br.action_required IS NOT NULL
        ORDER BY bm.meeting_date DESC
    """).fetchall()

    db.close()
    return render_template('church/board/home.html',
        board_members=board_members,
        upcoming_meetings=upcoming_meetings,
        pending_resolutions=pending_resolutions,
        year=year, quarters=QUARTERS,
        active_page='church_board', **_ctx(user))


@board_bp.route('/compose', methods=['GET', 'POST'])
@login_required
@csrf_protect
def compose_board():
    """Manage board composition."""
    user = get_current_user()
    if not _can_manage(user['role']):
        return redirect('/')
    db = get_db()

    if request.method == 'POST':
        f = request.form
        action = f.get('action')
        if action == 'add':
            db.execute("""
                INSERT INTO church_board
                (member_id, position, department_id, appointed_date, notes)
                VALUES (?,?,?,?,?)
            """, (
                int(f.get('member_id')),
                f.get('position'),
                int(f.get('department_id')) if f.get('department_id') else None,
                f.get('appointed_date') or None,
                f.get('notes') or None
            ))
            db.commit()
        elif action == 'remove':
            db.execute("UPDATE church_board SET is_active=0 WHERE id=?", (int(f.get('board_id')),))
            db.commit()
        db.close()
        return redirect('/church/board/')

    members = db.execute(
        "SELECT * FROM members WHERE membership_status='Active' ORDER BY last_name, first_name"
    ).fetchall()
    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    current_board = db.execute("""
        SELECT cb.*, m.first_name || ' ' || m.last_name as member_name
        FROM church_board cb JOIN members m ON cb.member_id=m.id
        WHERE cb.is_active=1 ORDER BY cb.position
    """).fetchall()
    db.close()
    return render_template('church/board/compose.html',
        members=members, departments=departments,
        current_board=current_board, positions=BOARD_POSITIONS,
        active_page='church_board', **_ctx(user))


# ── BOARD MEETINGS ─────────────────────────────────────────────────────────────
@board_bp.route('/meetings')
@login_required
def meetings():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'CHURCH_BOARD_MEMBER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))
    meetings_list = db.execute("""
        SELECT bm.*, u.full_name as presided_by_name,
               COUNT(br.id) as resolution_count
        FROM board_meetings bm
        LEFT JOIN users u ON bm.presided_by_id = u.id
        LEFT JOIN board_resolutions br ON br.meeting_id = bm.id
        WHERE bm.year = ?
        GROUP BY bm.id
        ORDER BY bm.meeting_date DESC
    """, (year,)).fetchall()
    db.close()
    return render_template('church/board/meetings.html',
        meetings=meetings_list, year=year,
        active_page='church_board', **_ctx(user))


@board_bp.route('/meetings/new', methods=['GET', 'POST'])
@login_required
@csrf_protect
def new_meeting():
    user = get_current_user()
    if not _can_manage(user['role']):
        return redirect('/')
    db = get_db()

    if request.method == 'POST':
        f = request.form
        year = int(f.get('year', datetime.now().year))
        quarter = int(f.get('quarter', 1))
        db.execute("""
            INSERT INTO board_meetings
            (title, meeting_type, quarter, year, meeting_date, venue,
             agenda, status, presided_by_id, created_by_id)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (
            f.get('title'),
            f.get('meeting_type', 'Quarterly Board'),
            quarter, year,
            f.get('meeting_date'),
            f.get('venue') or None,
            f.get('agenda') or None,
            f.get('status', 'Planned'),
            int(f.get('presided_by_id')) if f.get('presided_by_id') else None,
            user['id']
        ))
        db.commit()
        mid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        log_action(db, 'CREATE', 'board_meeting', mid,
                   f"Board meeting scheduled: {f.get('title')}", user['id'])
        db.close()
        return redirect(f'/church/board/meetings/{mid}')

    presiders = db.execute(
        "SELECT * FROM users WHERE role IN ('CHURCH_STAFF','CHURCH_TREASURER','ADMIN','SUPER_ADMIN') AND is_active=1"
    ).fetchall()
    db.close()
    return render_template('church/board/meeting_form.html',
        presiders=presiders, meeting=None,
        meeting_types=MEETING_TYPES, quarters=QUARTERS,
        active_page='church_board', **_ctx(user))


@board_bp.route('/meetings/<int:mid>')
@login_required
def meeting_detail(mid):
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'CHURCH_BOARD_MEMBER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()
    meeting = db.execute(
        "SELECT bm.*, u.full_name as presided_by_name FROM board_meetings bm "
        "LEFT JOIN users u ON bm.presided_by_id=u.id WHERE bm.id=?", (mid,)
    ).fetchone()
    if not meeting:
        db.close(); return redirect('/church/board/meetings')

    resolutions = db.execute(
        "SELECT br.*, m.first_name||' '||m.last_name as responsible_name "
        "FROM board_resolutions br LEFT JOIN members m ON br.responsible_id=m.id "
        "WHERE br.meeting_id=? ORDER BY br.id", (mid,)
    ).fetchall()

    # Quarterly report data if this is a board meeting
    quarterly_report = None
    if meeting['quarter']:
        quarterly_report = _build_quarterly_report(
            db, meeting['year'], meeting['quarter']
        )

    db.close()
    return render_template('church/board/meeting_detail.html',
        meeting=meeting, resolutions=resolutions,
        quarterly_report=quarterly_report,
        can_manage=_can_manage(user['role']),
        active_page='church_board', **_ctx(user))


@board_bp.route('/meetings/<int:mid>/minutes', methods=['POST'])
@login_required
@csrf_protect
def save_minutes(mid):
    user = get_current_user()
    if not _can_manage(user['role']): return redirect('/')
    db = get_db()
    f = request.form
    db.execute("""
        UPDATE board_meetings SET
            minutes=?, status=?, quorum_present=?
        WHERE id=?
    """, (f.get('minutes'), f.get('status', 'Completed'),
          1 if f.get('quorum_present') else 0, mid))
    db.commit()
    db.close()
    return redirect(f'/church/board/meetings/{mid}')


@board_bp.route('/meetings/<int:mid>/resolution', methods=['POST'])
@login_required
@csrf_protect
def add_resolution(mid):
    user = get_current_user()
    if not _can_manage(user['role']): return redirect('/')
    db = get_db()
    f = request.form
    # Auto-number
    count = db.execute("SELECT COUNT(*) FROM board_resolutions WHERE meeting_id=?", (mid,)).fetchone()[0]
    meeting = db.execute("SELECT * FROM board_meetings WHERE id=?", (mid,)).fetchone()
    res_num = f"RES/{meeting['year']}/{meeting['quarter'] or 0}/{count+1:02d}"

    db.execute("""
        INSERT INTO board_resolutions
        (meeting_id, resolution_number, description, proposed_by, seconded_by,
         status, action_required, responsible_id, due_date, notes)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    """, (mid, res_num, f.get('description'), f.get('proposed_by'),
          f.get('seconded_by'), f.get('status', 'Passed'),
          f.get('action_required') or None,
          int(f.get('responsible_id')) if f.get('responsible_id') else None,
          f.get('due_date') or None, f.get('notes') or None))
    db.commit()
    db.close()
    return redirect(f'/church/board/meetings/{mid}')


# ── QUARTERLY REPORT ───────────────────────────────────────────────────────────
@board_bp.route('/quarterly-report')
@login_required
def quarterly_report():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN', 'ADMIN', 'CHURCH_TREASURER',
                             'CHURCH_BOARD_MEMBER', 'CHURCH_STAFF'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config.get('CURRENT_YEAR', 2025)))
    quarter = int(request.args.get('quarter', 1))

    report = _build_quarterly_report(db, year, quarter)
    db.close()
    return render_template('church/board/quarterly_report.html',
        report=report, year=year, quarter=quarter,
        quarters=QUARTERS, active_page='church_board', **_ctx(user))


def _build_quarterly_report(db, year: int, quarter: int) -> dict:
    """Build the full quarterly report data."""
    q_months = {
        1: (1, 2, 3), 2: (4, 5, 6), 3: (7, 8, 9), 4: (10, 11, 12)
    }
    months = q_months.get(quarter, (1, 2, 3))
    month_start, month_end = months[0], months[-1]

    # Financial summary
    def month_filter(col='donation_date'):
        return (f"strftime('%Y',{col})=? AND CAST(strftime('%m',{col}) AS INT) BETWEEN ? AND ?",
                [str(year), month_start, month_end])

    wh, params = month_filter()

    total_income = db.execute(
        f"SELECT COALESCE(SUM(amount),0) FROM donations WHERE {wh}", params
    ).fetchone()[0]

    income_by_type = db.execute(
        f"SELECT donation_type, SUM(amount) total, COUNT(*) cnt "
        f"FROM donations WHERE {wh} GROUP BY donation_type ORDER BY total DESC",
        params
    ).fetchall()

    # Disbursements
    dwh, dparams = month_filter('disbursement_date')
    total_disbursed = db.execute(
        f"SELECT COALESCE(SUM(amount),0) FROM fund_disbursements WHERE {dwh}", dparams
    ).fetchone()[0]

    disbursements_by_dept = db.execute(
        f"""SELECT d.name as dept_name, d.icon, SUM(fd.amount) total
            FROM fund_disbursements fd JOIN departments d ON fd.department_id=d.id
            WHERE {dwh} GROUP BY fd.department_id ORDER BY total DESC""",
        dparams
    ).fetchall()

    # SDA Remittances
    rwh, rparams = (
        "strftime('%Y',sent_date)=? AND CAST(strftime('%m',sent_date) AS INT) BETWEEN ? AND ?",
        [str(year), month_start, month_end]
    )
    remittances = db.execute(
        f"SELECT remittance_type, recipient_entity, SUM(amount) total "
        f"FROM sda_remittances WHERE {rwh} GROUP BY remittance_type, recipient_entity ORDER BY total DESC",
        rparams
    ).fetchall()
    total_remitted = sum(r['total'] or 0 for r in remittances)

    # Membership
    total_members = db.execute("SELECT COUNT(*) FROM members WHERE membership_status='Active'").fetchone()[0]
    new_members = db.execute(
        f"SELECT COUNT(*) FROM members WHERE {month_filter('membership_date')[0]}",
        month_filter('membership_date')[1]
    ).fetchone()[0]

    # Events
    ewh = f"strftime('%Y',start_date)=? AND CAST(strftime('%m',start_date) AS INT) BETWEEN ? AND ?"
    events_held = db.execute(
        f"SELECT title, event_type, actual_attendance, start_date "
        f"FROM events WHERE {ewh} AND status='Completed' ORDER BY start_date",
        [str(year), month_start, month_end]
    ).fetchall()

    # Fund requests
    frwh = f"year=? AND quarter=?"
    pending_requests = db.execute(
        f"SELECT COUNT(*) FROM fund_requests WHERE {frwh} AND status='Pending'",
        [year, quarter]
    ).fetchone()[0]
    approved_requests = db.execute(
        f"SELECT COUNT(*) FROM fund_requests WHERE {frwh} AND status IN ('Approved','Disbursed')",
        [year, quarter]
    ).fetchone()[0]

    # Development projects progress
    dev_projects = db.execute(
        "SELECT title, project_type, total_budget, amount_raised, amount_spent, status "
        "FROM development_projects WHERE status NOT IN ('Completed','Cancelled') "
        "ORDER BY status, total_budget DESC"
    ).fetchall()

    return {
        'year': year, 'quarter': quarter,
        'quarter_name': QUARTERS.get(quarter, ''),
        'total_income': float(total_income),
        'total_disbursed': float(total_disbursed),
        'total_remitted': float(total_remitted),
        'net_balance': float(total_income) - float(total_disbursed) - float(total_remitted),
        'income_by_type': income_by_type,
        'disbursements_by_dept': disbursements_by_dept,
        'remittances': remittances,
        'total_members': total_members,
        'new_members': new_members,
        'events_held': events_held,
        'events_count': len(events_held),
        'pending_requests': pending_requests,
        'approved_requests': approved_requests,
        'dev_projects': dev_projects,
    }
