from flask import Blueprint, render_template, request, redirect, current_app
from app.database import get_db_wrapped as get_db
from app.utils.csrf import csrf_protect
from app.utils.audit import log_action
from app.utils.auth import login_required, get_current_user, user_initials
from app.utils.helpers import (generate_admission_number, generate_fee_receipt,
                                generate_employee_number)
from datetime import datetime, date

# ─── STUDENTS ──────────────────────────────────────────────────────────────────
students_bp = Blueprint('school_students', __name__, url_prefix='/school/students')

GRADE_LEVELS = ['PP1','PP2','Grade 1','Grade 2','Grade 3','Grade 4',
                'Grade 5','Grade 6','JSS 1','JSS 2','JSS 3']

def _ctx(user):
    return {'user': user, 'user_initials': user_initials(user['full_name']),
            'settings': current_app.config}

@students_bp.route('/')
@login_required
@csrf_protect
def list_students():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN','ADMIN','SCHOOL_BURSAR','SCHOOL_HEAD','TEACHER'):
        from flask import redirect as _r; return _r('/')
    search = request.args.get('search', '').strip()
    grade = request.args.get('grade', '')
    page = max(1, int(request.args.get('page', 1)))
    per_page = 20
    db = get_db()
    try:
        where, params = ["s.is_active=1"], []
        if search:
            where.append("(s.first_name||' '||s.last_name LIKE ? OR s.admission_number LIKE ?)")
            params += [f'%{search}%', f'%{search}%']
        if grade:
            where.append("s.current_grade=?"); params.append(grade)
        w = "WHERE " + " AND ".join(where)
        total = db.execute(f"SELECT COUNT(*) FROM students s {w}", params).fetchone()[0]
        students = db.execute(
            f"SELECT * FROM students s {w} ORDER BY s.current_grade, s.last_name, s.first_name LIMIT ? OFFSET ?",
            params + [per_page, (page-1)*per_page]
        ).fetchall()
    finally:
        db.close()
    return render_template('school/students/list.html',
        students=students, total=total, page=page,
        total_pages=(total+per_page-1)//per_page,
        search=search, grade_filter=grade, grade_levels=GRADE_LEVELS,
        active_page='school_students', **_ctx(user))

@students_bp.route('/new', methods=['GET','POST'])
@login_required
@csrf_protect
def new_student():
    user = get_current_user()
    db = get_db()
    try:
        parents = db.execute("SELECT * FROM parents WHERE is_active=1 ORDER BY last_name").fetchall()
        if request.method == 'POST':
            f = request.form
            adm = generate_admission_number(db)
            db.execute("""
                INSERT INTO students (admission_number, first_name, middle_name, last_name,
                    date_of_birth, gender, birth_certificate_no, nemis_no, admission_date,
                    current_grade, parent_id, guardian_name, guardian_phone, guardian_relation,
                    medical_conditions, is_church_member, church_name, notes)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (adm, f.get('first_name','').strip(), f.get('middle_name') or None,
                  f.get('last_name','').strip(), f.get('date_of_birth') or None,
                  f.get('gender') or None, f.get('birth_certificate_no') or None,
                  f.get('nemis_no') or None,
                  f.get('admission_date') or date.today().isoformat(),
                  f.get('current_grade'),
                  int(f.get('parent_id')) if f.get('parent_id') and f.get('parent_id').strip() else None,
                  f.get('guardian_name') or None, f.get('guardian_phone') or None,
                  f.get('guardian_relation') or None, f.get('medical_conditions') or None,
                  1 if f.get('is_church_member') else 0,
                  f.get('church_name') or None, f.get('notes') or None))
            db.commit()
            sid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            return redirect(f'/school/students/{sid}')
    finally:
        db.close()
    return render_template('school/students/form.html',
        student=None, parents=parents, grade_levels=GRADE_LEVELS,
        today=date.today().isoformat(), active_page='school_students', **_ctx(user))

@students_bp.route('/<int:sid>')
@login_required
@csrf_protect
def detail(sid):
    user = get_current_user()
    db = get_db()
    try:
        student = db.execute("SELECT * FROM students WHERE id=?", (sid,)).fetchone()
        if not student: return redirect('/school/students')
        recent_att = db.execute(
            "SELECT * FROM attendances WHERE student_id=? ORDER BY date DESC LIMIT 10", (sid,)
        ).fetchall()
        fee_payments = db.execute(
            "SELECT * FROM fee_payments WHERE student_id=? ORDER BY payment_date DESC", (sid,)
        ).fetchall()
        total_paid = sum(fp['amount_paid'] for fp in fee_payments)
        total_balance = sum(fp['balance'] for fp in fee_payments if fp['balance'] > 0)
        recent_assessments = db.execute("""
            SELECT a.*, la.name as la_name
            FROM assessments a JOIN learning_areas la ON a.learning_area_id=la.id
            WHERE a.student_id=? ORDER BY a.created_at DESC LIMIT 10
        """, (sid,)).fetchall()
    finally:
        db.close()
    return render_template('school/students/detail.html',
        student=student, recent_attendance=recent_att,
        fee_payments=fee_payments, total_paid=total_paid,
        total_balance=total_balance, recent_assessments=recent_assessments,
        active_page='school_students', **_ctx(user))

@students_bp.route('/<int:sid>/edit', methods=['GET','POST'])
@login_required
@csrf_protect
def edit_student(sid):
    user = get_current_user()
    db = get_db()
    try:
        student = db.execute("SELECT * FROM students WHERE id=?", (sid,)).fetchone()
        if not student: return redirect('/school/students')
        parents = db.execute("SELECT * FROM parents WHERE is_active=1 ORDER BY last_name").fetchall()
        if request.method == 'POST':
            f = request.form
            db.execute("""
                UPDATE students SET first_name=?, middle_name=?, last_name=?,
                    date_of_birth=?, gender=?, current_grade=?, parent_id=?,
                    guardian_name=?, guardian_phone=?, guardian_relation=?,
                    medical_conditions=?, notes=?, updated_at=?
                WHERE id=?
            """, (f.get('first_name','').strip(), f.get('middle_name') or None,
                  f.get('last_name','').strip(), f.get('date_of_birth') or None,
                  f.get('gender') or None, f.get('current_grade'),
                  int(f.get('parent_id')) if f.get('parent_id') and f.get('parent_id').strip() else None,
                  f.get('guardian_name') or None, f.get('guardian_phone') or None,
                  f.get('guardian_relation') or None, f.get('medical_conditions') or None,
                  f.get('notes') or None, datetime.utcnow().isoformat(), sid))
            db.commit()
            return redirect(f'/school/students/{sid}')
    finally:
        db.close()
    return render_template('school/students/form.html',
        student=student, parents=parents, grade_levels=GRADE_LEVELS,
        active_page='school_students', **_ctx(user))


# ─── FEES ──────────────────────────────────────────────────────────────────────
fees_bp = Blueprint('school_fees', __name__, url_prefix='/school/fees')
FEE_TYPES = ['Tuition','Lunch','Activity Fee','Transport',
             'Books & Stationery','Uniform','Examination Fee','Other']

@fees_bp.route('/')
@login_required
@csrf_protect
def list_fees():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN','ADMIN','SCHOOL_BURSAR','SCHOOL_HEAD'):
        from flask import redirect as _r; return _r('/')
    now = datetime.now()
    term = int(request.args.get('term', current_app.config['CURRENT_TERM']))
    year = int(request.args.get('year', current_app.config['CURRENT_YEAR']))
    status = request.args.get('status', '')
    search = request.args.get('search', '').strip()
    page = max(1, int(request.args.get('page', 1)))
    per_page = 25
    db = get_db()
    try:
        where = ["fp.academic_year=?", "fp.term=?"]
        params = [year, term]
        if status:
            where.append("fp.status=?"); params.append(status)
        w = "WHERE " + " AND ".join(where)
        total = db.execute(f"SELECT COUNT(*) FROM fee_payments fp {w}", params).fetchone()[0]
        payments = db.execute(f"""
            SELECT fp.*, s.first_name||' '||s.last_name as student_name,
                   s.current_grade, s.id as student_id
            FROM fee_payments fp JOIN students s ON fp.student_id=s.id
            {w} ORDER BY fp.payment_date DESC LIMIT ? OFFSET ?
        """, params+[per_page,(page-1)*per_page]).fetchall()
        total_collected = db.execute(
            f"SELECT COALESCE(SUM(amount_paid),0) FROM fee_payments fp {w}", params
        ).fetchone()[0]
        total_outstanding = db.execute(
            f"SELECT COALESCE(SUM(balance),0) FROM fee_payments fp {w} AND fp.balance>0", params
        ).fetchone()[0]
    finally:
        db.close()
    return render_template('school/fees/list.html',
        payments=payments, total=total, page=page,
        total_pages=(total+per_page-1)//per_page,
        term=term, year=year, status=status, search=search,
        total_expected=float(total_collected) + float(total_outstanding),
        total_paid=float(total_collected),
        total_balance=float(total_outstanding),
        active_page='school_fees', **_ctx(user))

@fees_bp.route('/new', methods=['GET','POST'])
@login_required
@csrf_protect
def new_fee():
    user = get_current_user()
    db = get_db()
    try:
        students = db.execute(
            "SELECT * FROM students WHERE is_active=1 ORDER BY current_grade, last_name"
        ).fetchall()
        selected_sid = request.args.get('student_id', type=int)
        selected_student = None
        if selected_sid:
            selected_student = db.execute("SELECT * FROM students WHERE id=?", (selected_sid,)).fetchone()
        if request.method == 'POST':
            f = request.form
            due = float(f.get('amount_due', 0))
            paid = float(f.get('amount_paid', 0))
            balance = max(0, due - paid)
            status = 'Paid' if balance <= 0 else ('Partial' if paid > 0 else 'Unpaid')
            db.execute("""
                INSERT INTO fee_payments (receipt_number, student_id, academic_year, term,
                    fee_type, amount_due, amount_paid, balance, payment_date,
                    payment_method, reference_number, status, remarks, recorded_by_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (generate_fee_receipt(db), int(f.get('student_id')),
                  int(f.get('academic_year')), int(f.get('term')),
                  f.get('fee_type'), due, paid, balance,
                  f.get('payment_date') or date.today().isoformat(),
                  f.get('payment_method','Cash'),
                  f.get('reference_number') or None,
                  status, f.get('remarks') or None, user['id']))
            db.commit()
            return redirect('/school/fees')
    finally:
        db.close()
    return render_template('school/fees/form.html',
        students=students, selected_student=selected_student,
        fee_types=FEE_TYPES, today=date.today().isoformat(),
        current_year=current_app.config['CURRENT_YEAR'], current_term=current_app.config['CURRENT_TERM'],
        active_page='school_fees', **_ctx(user))

@fees_bp.route('/outstanding')
@login_required
@csrf_protect
def outstanding():
    user = get_current_user()
    term = int(request.args.get('term', current_app.config['CURRENT_TERM']))
    year = int(request.args.get('year', current_app.config['CURRENT_YEAR']))
    db = get_db()
    try:
        results = db.execute("""
            SELECT s.*, SUM(fp.balance) as total_balance
            FROM fee_payments fp JOIN students s ON fp.student_id=s.id
            WHERE fp.academic_year=? AND fp.term=? AND fp.balance>0
            GROUP BY s.id ORDER BY total_balance DESC
        """, (year, term)).fetchall()
    finally:
        db.close()
    return render_template('school/fees/outstanding.html',
        results=results, term=term, year=year,
        active_page='school_fees', **_ctx(user))


# ─── ATTENDANCE ────────────────────────────────────────────────────────────────
attendance_bp = Blueprint('school_attendance', __name__, url_prefix='/school/attendance')
STATUSES = ['Present','Absent','Late','Excused']

@attendance_bp.route('/')
@login_required
@csrf_protect
def mark_attendance():
    user = get_current_user()
    classroom_id = request.args.get('classroom_id', type=int)
    att_date_str = request.args.get('att_date', date.today().isoformat())
    db = get_db()
    try:
        classrooms = db.execute(
            "SELECT c.*, t.first_name||' '||t.last_name as teacher_name FROM classrooms c LEFT JOIN teachers t ON c.class_teacher_id=t.id WHERE c.is_active=1 ORDER BY c.grade_level, c.name"
        ).fetchall()
        selected_classroom = None
        students_with_status = []
        if classroom_id:
            selected_classroom = db.execute("SELECT * FROM classrooms WHERE id=?", (classroom_id,)).fetchone()
            if selected_classroom:
                enrolled = db.execute("""
                    SELECT s.* FROM students s
                    JOIN class_enrollments ce ON ce.student_id=s.id
                    WHERE ce.classroom_id=? AND ce.is_active=1 AND s.is_active=1
                    ORDER BY s.last_name, s.first_name
                """, (classroom_id,)).fetchall()
                existing = {
                    r['student_id']: r
                    for r in db.execute(
                        "SELECT * FROM attendances WHERE classroom_id=? AND date=?",
                        (classroom_id, att_date_str)
                    ).fetchall()
                }
                for s in enrolled:
                    att = existing.get(s['id'])
                    students_with_status.append({
                        'student': s,
                        'attendance': att,
                        'status': att['status'] if att else None
                    })
    finally:
        db.close()
    try:
        selected_date = datetime.strptime(att_date_str, "%Y-%m-%d").date()
    except Exception:
        selected_date = date.today()
    return render_template('school/attendance/mark.html',
        classrooms=classrooms, selected_classroom=selected_classroom,
        selected_date=selected_date, students_with_status=students_with_status,
        statuses=STATUSES, active_page='school_attendance', **_ctx(user))

@attendance_bp.route('/mark', methods=['POST'])
@login_required
@csrf_protect
def save_attendance():
    user = get_current_user()
    f = request.form
    classroom_id = int(f.get('classroom_id'))
    att_date = f.get('attendance_date')
    db = get_db()
    try:
        student_ids = [int(k.replace('status_','')) for k in f.keys() if k.startswith('status_')]
        for sid in student_ids:
            status = f.get(f'status_{sid}', 'Present')
            remarks = f.get(f'remarks_{sid}', '') or None
            existing = db.execute(
                "SELECT id FROM attendances WHERE student_id=? AND classroom_id=? AND date=?",
                (sid, classroom_id, att_date)
            ).fetchone()
            if existing:
                db.execute(
                    "UPDATE attendances SET status=?, remarks=?, recorded_by_id=? WHERE id=?",
                    (status, remarks, user['id'], existing['id'])
                )
            else:
                db.execute(
                    "INSERT INTO attendances (student_id, classroom_id, date, status, remarks, recorded_by_id) VALUES (?,?,?,?,?,?)",
                    (sid, classroom_id, att_date, status, remarks, user['id'])
                )
        db.commit()
    finally:
        db.close()
    return redirect(f'/school/attendance?classroom_id={classroom_id}&att_date={att_date}')

@attendance_bp.route('/report')
@login_required
@csrf_protect
def report():
    user = get_current_user()
    classroom_id = request.args.get('classroom_id', type=int)
    now = datetime.now()
    month = int(request.args.get('month', now.month))
    year = int(request.args.get('year', now.year))
    db = get_db()
    try:
        classrooms = db.execute(
            "SELECT * FROM classrooms WHERE is_active=1 ORDER BY grade_level, name"
        ).fetchall()
        selected_classroom = None
        report_data = []
        if classroom_id:
            selected_classroom = db.execute("SELECT c.*, t.first_name||' '||t.last_name as teacher_name FROM classrooms c LEFT JOIN teachers t ON c.class_teacher_id=t.id WHERE c.id=?", (classroom_id,)).fetchone()
            enrolled = db.execute("""
                SELECT s.* FROM students s JOIN class_enrollments ce ON ce.student_id=s.id
                WHERE ce.classroom_id=? AND ce.is_active=1 AND s.is_active=1
                ORDER BY s.last_name
            """, (classroom_id,)).fetchall()
            for s in enrolled:
                atts = db.execute("""
                    SELECT status FROM attendances
                    WHERE student_id=? AND classroom_id=?
                    AND strftime('%Y', date)=? AND strftime('%m', date)=?
                """, (s['id'], classroom_id, str(year), f"{month:02d}")).fetchall()
                present = sum(1 for a in atts if a['status']=='Present')
                absent = sum(1 for a in atts if a['status']=='Absent')
                late = sum(1 for a in atts if a['status']=='Late')
                total = len(atts)
                pct = round(present/total*100) if total > 0 else 0
                report_data.append({'student':s,'present':present,'absent':absent,
                                    'late':late,'total':total,'percentage':pct})
    finally:
        db.close()
    return render_template('school/attendance/report.html',
        classrooms=classrooms, selected_classroom=selected_classroom,
        classroom_id=classroom_id, month=month, year=year, report_data=report_data,
        active_page='school_attendance', **_ctx(user))


# ─── ASSESSMENTS ───────────────────────────────────────────────────────────────
assessments_bp = Blueprint('school_assessments', __name__, url_prefix='/school/assessments')
CBC_AREAS = {
    'lower_primary': ['Literacy Activities','Kiswahili Language Activities',
        'Mathematical Activities','Environmental Activities',
        'Hygiene and Nutrition Activities','Religious Education Activities',
        'Movement and Creative Activities'],
    'upper_primary': ['English','Kiswahili','Mathematics','Integrated Science',
        'Social Studies','Religious Education','Creative Arts',
        'Physical and Health Education','Home Science','Agriculture','ICT'],
    'junior_secondary': ['English','Kiswahili','Mathematics','Integrated Science',
        'Social Studies','Creative Arts and Sports','Pre-Technical Studies',
        'Business Studies','Agriculture','Life Skills Education','Religious Education']
}
PERF_LEVELS = ['EE','ME','AE','BE']
ASSESS_TYPES = ['Formative','Summative','Portfolio','Observation','Project']

@assessments_bp.route('/')
@login_required
@csrf_protect
def home():
    user = get_current_user()
    now = datetime.now()
    classroom_id = request.args.get('classroom_id', type=int)
    term = int(request.args.get('term', current_app.config['CURRENT_TERM']))
    year = int(request.args.get('year', now.year))
    db = get_db()
    try:
        classrooms = db.execute(
            "SELECT * FROM classrooms WHERE is_active=1 ORDER BY grade_level"
        ).fetchall()
        learning_areas = db.execute("SELECT * FROM learning_areas WHERE is_active=1").fetchall()
        selected_classroom = db.execute("SELECT * FROM classrooms WHERE id=?", (classroom_id,)).fetchone() if classroom_id else None
        # Assessments list with joins
        where = ["a.academic_year=?", "a.term=?"]; params = [year, term]
        if classroom_id: where.append("a.classroom_id=?"); params.append(classroom_id)
        lvl_filter = request.args.get('level','')
        if lvl_filter: where.append("a.performance_level=?"); params.append(lvl_filter)
        w = "WHERE " + " AND ".join(where)
        sql = (
            "SELECT a.*, s.first_name||' '||s.last_name as student_name,"
            "s.current_grade as grade, la.name as learning_area_name,"
            "u.full_name as teacher_name "
            "FROM assessments a "
            "LEFT JOIN students s ON a.student_id=s.id "
            "LEFT JOIN learning_areas la ON a.learning_area_id=la.id "
            "LEFT JOIN users u ON a.recorded_by_id=u.id "
            + w + " ORDER BY a.id DESC LIMIT 100"
        )
        assessments_list = db.execute(sql, params).fetchall()
        counts_rows = db.execute(
            "SELECT performance_level, COUNT(*) cnt FROM assessments a " + w + " GROUP BY performance_level",
            params
        ).fetchall()
        counts = {r['performance_level']: r['cnt'] for r in counts_rows}
    finally:
        db.close()
    return render_template('school/assessments/home.html',
        classrooms=classrooms, selected_classroom=selected_classroom,
        learning_areas=learning_areas, classroom_id=classroom_id,
        assessments=assessments_list, counts=counts,
        term=term, year=year, performance_levels=PERF_LEVELS,
        cbc_areas=CBC_AREAS, active_page='school_assessments', **_ctx(user))

@assessments_bp.route('/new', methods=['GET','POST'])
@login_required
@csrf_protect
def new_assessment():
    user = get_current_user()
    db = get_db()
    try:
        students = db.execute(
            "SELECT * FROM students WHERE is_active=1 ORDER BY current_grade, last_name"
        ).fetchall()
        classrooms = db.execute("SELECT * FROM classrooms WHERE is_active=1").fetchall()
        learning_areas = db.execute("SELECT * FROM learning_areas WHERE is_active=1").fetchall()
        selected_sid = request.args.get('student_id', type=int)
        selected_cid = request.args.get('classroom_id', type=int)
        selected_student = db.execute("SELECT * FROM students WHERE id=?", (selected_sid,)).fetchone() if selected_sid else None
        selected_classroom = db.execute("SELECT * FROM classrooms WHERE id=?", (selected_cid,)).fetchone() if selected_cid else None

        if request.method == 'POST':
            f = request.form
            score_val = float(f.get('score')) if f.get('score') and f.get('score').strip() else None
            max_val = float(f.get('max_score')) if f.get('max_score') and f.get('max_score').strip() else None
            db.execute("""
                INSERT INTO assessments (student_id, classroom_id, learning_area_id,
                    academic_year, term, strand, sub_strand, assessment_type,
                    assessment_date, performance_level, score, max_score,
                    teacher_observation, areas_of_strength, areas_for_improvement,
                    teacher_comment, recorded_by_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (int(f.get('student_id')), int(f.get('classroom_id')),
                  int(f.get('learning_area_id')), int(f.get('academic_year')),
                  int(f.get('term')), f.get('strand') or None,
                  f.get('sub_strand') or None, f.get('assessment_type') or None,
                  f.get('assessment_date') or None, f.get('performance_level') or None,
                  score_val, max_val,
                  f.get('teacher_observation') or None, f.get('areas_of_strength') or None,
                  f.get('areas_for_improvement') or None, f.get('teacher_comment') or None,
                  user['id']))
            db.commit()
            return redirect(f"/school/students/{f.get('student_id')}")
    finally:
        db.close()
    return render_template('school/assessments/form.html',
        students=students, classrooms=classrooms, learning_areas=learning_areas,
        selected_student=selected_student, selected_classroom=selected_classroom,
        performance_levels=PERF_LEVELS, assessment_types=ASSESS_TYPES,
        today=date.today().isoformat(), current_year=datetime.now().year,
        current_term=current_app.config['CURRENT_TERM'],
        cbc_areas=CBC_AREAS, active_page='school_assessments', **_ctx(user))

@assessments_bp.route('/class-report')
@login_required
@csrf_protect
def class_report():
    user = get_current_user()
    classroom_id = request.args.get('classroom_id', type=int)
    now = datetime.now()
    la_id = request.args.get('learning_area_id', type=int)
    term = int(request.args.get('term', current_app.config['CURRENT_TERM']))
    year = int(request.args.get('year', now.year))
    db = get_db()
    try:
        classroom = db.execute(
            "SELECT c.*, t.first_name||' '||t.last_name as teacher_name FROM classrooms c LEFT JOIN teachers t ON c.class_teacher_id=t.id WHERE c.id=?",
            (classroom_id,)
        ).fetchone() if classroom_id else None
        learning_areas = db.execute("SELECT * FROM learning_areas WHERE is_active=1").fetchall()
        students, student_assessments, level_counts = [], {}, {'EE':0,'ME':0,'AE':0,'BE':0}
        if classroom:
            enrolled = db.execute("""
                SELECT s.* FROM students s JOIN class_enrollments ce ON ce.student_id=s.id
                WHERE ce.classroom_id=? AND ce.is_active=1 ORDER BY s.last_name
            """, (classroom_id,)).fetchall()
            students = list(enrolled)
            q = "SELECT a.*, la.name as la_name FROM assessments a JOIN learning_areas la ON a.learning_area_id=la.id WHERE a.classroom_id=? AND a.academic_year=? AND a.term=?"
            qp = [classroom_id, year, term]
            if la_id:
                q += " AND a.learning_area_id=?"; qp.append(la_id)
            all_assessments = db.execute(q, qp).fetchall()
            for s in students:
                sa = [a for a in all_assessments if a['student_id']==s['id']]
                student_assessments[s['id']] = sa
                for a in sa:
                    pl = a['performance_level']
                    if pl and pl in level_counts:
                        level_counts[pl] += 1
    finally:
        db.close()
    return render_template('school/assessments/class_report.html',
        classroom=classroom, students=students, student_assessments=student_assessments,
        learning_areas=learning_areas, selected_la=la_id,
        term=term, year=year, level_counts=level_counts,
        performance_levels=PERF_LEVELS, active_page='school_assessments', **_ctx(user))


# ─── CLASSES & TEACHERS ────────────────────────────────────────────────────────
classes_bp = Blueprint('school_classes', __name__, url_prefix='/school')

@classes_bp.route('/teachers')
@login_required
@csrf_protect
def list_teachers():
    user = get_current_user()
    db = get_db()
    try:
        teachers = db.execute("""
            SELECT t.*,
                (SELECT GROUP_CONCAT(c.name, ', ') FROM classrooms c WHERE c.class_teacher_id=t.id AND c.is_active=1) as class_names
            FROM teachers t WHERE t.is_active=1 ORDER BY t.last_name
        """).fetchall()
    finally:
        db.close()
    return render_template('school/teachers/list.html',
        teachers=teachers, active_page='school_teachers', **_ctx(user))

@classes_bp.route('/teachers/new', methods=['GET','POST'])
@login_required
@csrf_protect
def new_teacher():
    user = get_current_user()
    db = get_db()
    try:
        if request.method == 'POST':
            f = request.form
            emp = generate_employee_number(db)
            db.execute("""
                INSERT INTO teachers (employee_number, first_name, last_name, phone, email,
                    tsc_number, qualification, specialization, hire_date, notes)
                VALUES (?,?,?,?,?,?,?,?,?,?)
            """, (emp, f.get('first_name','').strip(), f.get('last_name','').strip(),
                  f.get('phone') or None, f.get('email') or None,
                  f.get('tsc_number') or None, f.get('qualification') or None,
                  f.get('specialization') or None, f.get('hire_date') or None,
                  f.get('notes') or None))
            db.commit()
            return redirect('/school/teachers')
    finally:
        db.close()
    return render_template('school/teachers/form.html',
        teacher=None, active_page='school_teachers', **_ctx(user))

@classes_bp.route('/teachers/<int:tid>')
@login_required
@csrf_protect
def teacher_detail(tid):
    user = get_current_user()
    db = get_db()
    try:
        teacher = db.execute("SELECT * FROM teachers WHERE id=?", (tid,)).fetchone()
        if not teacher: return redirect('/school/teachers')
        classes = db.execute(
            "SELECT * FROM classrooms WHERE class_teacher_id=? AND is_active=1", (tid,)
        ).fetchall()
    finally:
        db.close()
    return render_template('school/teachers/detail.html',
        teacher=teacher, classes=classes, active_page='school_teachers', **_ctx(user))

@classes_bp.route('/classes')
@login_required
@csrf_protect
def list_classes():
    user = get_current_user()
    db = get_db()
    try:
        classrooms = db.execute("""
            SELECT c.*, t.first_name||' '||t.last_name as teacher_name
            FROM classrooms c LEFT JOIN teachers t ON c.class_teacher_id=t.id
            WHERE c.is_active=1 ORDER BY c.grade_level, c.name
        """).fetchall()
        class_data = []
        for cls in classrooms:
            cnt = db.execute(
                "SELECT COUNT(*) FROM class_enrollments WHERE classroom_id=? AND is_active=1",
                (cls['id'],)
            ).fetchone()[0]
            class_data.append({'cls': cls, 'student_count': cnt})
    finally:
        db.close()
    return render_template('school/classes/list.html',
        class_data=class_data, active_page='school_classes', **_ctx(user))

@classes_bp.route('/classes/new', methods=['GET','POST'])
@login_required
@csrf_protect
def new_class():
    user = get_current_user()
    db = get_db()
    try:
        teachers = db.execute(
            "SELECT * FROM teachers WHERE is_active=1 ORDER BY last_name"
        ).fetchall()
        if request.method == 'POST':
            f = request.form
            db.execute("""
                INSERT INTO classrooms (name, grade_level, stream, academic_year,
                    class_teacher_id, room_number, capacity)
                VALUES (?,?,?,?,?,?,?)
            """, (f.get('name','').strip(), f.get('grade_level'),
                  f.get('stream') or None, int(f.get('academic_year',2025)),
                  int(f.get('class_teacher_id')) if f.get('class_teacher_id') and f.get('class_teacher_id').strip() else None,
                  f.get('room_number') or None,
                  int(f.get('capacity')) if f.get('capacity') and f.get('capacity').strip() else None))
            db.commit()
            cid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            return redirect(f'/school/classes/{cid}')
    finally:
        db.close()
    return render_template('school/classes/form.html',
        classroom=None, teachers=teachers, grade_levels=GRADE_LEVELS,
        current_year=datetime.now().year,
        active_page='school_classes', **_ctx(user))

@classes_bp.route('/classes/<int:cid>')
@login_required
@csrf_protect
def class_detail(cid):
    user = get_current_user()
    db = get_db()
    try:
        cls = db.execute("""
            SELECT c.*, t.first_name||' '||t.last_name as teacher_name
            FROM classrooms c LEFT JOIN teachers t ON c.class_teacher_id=t.id
            WHERE c.id=?
        """, (cid,)).fetchone()
        if not cls: return redirect('/school/classes')
        enrolled = db.execute("""
            SELECT s.* FROM students s JOIN class_enrollments ce ON ce.student_id=s.id
            WHERE ce.classroom_id=? AND ce.is_active=1 AND s.is_active=1
            ORDER BY s.last_name, s.first_name
        """, (cid,)).fetchall()
        enrolled_ids = [s['id'] for s in enrolled]
        available = db.execute(
            "SELECT * FROM students WHERE is_active=1 AND current_grade=? ORDER BY last_name",
            (cls['grade_level'],)
        ).fetchall()
        available = [s for s in available if s['id'] not in enrolled_ids]
    finally:
        db.close()
    return render_template('school/classes/detail.html',
        cls=cls, students=enrolled, available_students=available,
        active_page='school_classes', **_ctx(user))

@classes_bp.route('/classes/<int:cid>/enroll', methods=['POST'])
@login_required
@csrf_protect
def enroll_student(cid):
    f = request.form
    db = get_db()
    try:
        sid = int(f.get('student_id'))
        exists = db.execute(
            "SELECT id FROM class_enrollments WHERE student_id=? AND classroom_id=? AND is_active=1",
            (sid, cid)
        ).fetchone()
        if not exists:
            db.execute("""
                INSERT INTO class_enrollments
                    (student_id, classroom_id, academic_year, term, enrollment_date)
                VALUES (?,?,?,?,?)
            """, (sid, cid, int(f.get('academic_year',2025)),
                  int(f.get('term',1)), date.today().isoformat()))
            db.commit()
    finally:
        db.close()
    return redirect(f'/school/classes/{cid}')


# ── FEE STRUCTURE BLUEPRINT (School Bursar only) ─────────────────────────────
fee_structure_bp = Blueprint('fee_structure', __name__, url_prefix='/school/fees')

@fee_structure_bp.route('/structure')
@login_required
def fee_structure_list():
    user = get_current_user()
    role = user['role']
    if role not in ('SUPER_ADMIN','SCHOOL_BURSAR','SCHOOL_HEAD','PARENT','ADMIN','TEACHER','CHURCH_TREASURER'):
        return redirect('/')
    db = get_db()
    year = int(request.args.get('year', current_app.config['CURRENT_YEAR']))
    term = int(request.args.get('term', current_app.config['CURRENT_TERM']))
    structures = db.execute("""
        SELECT fs.*, u.full_name as created_by_name
        FROM fee_structures fs
        LEFT JOIN users u ON fs.created_by_id = u.id
        WHERE fs.academic_year=? AND fs.term=? AND fs.is_active=1
        ORDER BY fs.grade_band, fs.is_annual, fs.fee_type
    """, (year, term)).fetchall()
    db.close()

    # Group by grade band
    bands = {}
    for s in structures:
        b = s['grade_band']
        if b not in bands:
            bands[b] = {'fees': [], 'total': 0}
        bands[b]['fees'].append(s)
        if not s['is_annual']:
            bands[b]['total'] += s['amount']

    return render_template('school/fees/structure.html',
        bands=bands, year=year, term=term,
        can_edit=(role in ('SUPER_ADMIN','SCHOOL_BURSAR')),
        active_page='fee_structure', **_ctx(user))

@fee_structure_bp.route('/structure/new', methods=['GET','POST'])
@login_required
@csrf_protect
def fee_structure_new():
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN','SCHOOL_BURSAR'):
        return redirect('/')
    db = get_db()
    GRADE_BANDS = [
        ('Pre-Primary', 'PP1,PP2'),
        ('Lower Primary', 'Grade 1,Grade 2,Grade 3'),
        ('Upper Primary', 'Grade 4,Grade 5,Grade 6'),
        ('Junior Secondary', 'JSS 1,JSS 2,JSS 3'),
        ('All Grades', 'PP1,PP2,Grade 1,Grade 2,Grade 3,Grade 4,Grade 5,Grade 6,JSS 1'),
    ]
    if request.method == 'POST':
        f = request.form
        grade_band = f.get('grade_band','').strip()
        grade_levels_map = dict(GRADE_BANDS)
        grade_levels = grade_levels_map.get(grade_band, f.get('grade_levels',''))
        try:
            db.execute("""INSERT INTO fee_structures
                (academic_year,term,grade_band,grade_levels,fee_type,amount,
                 is_optional,is_annual,description,due_date,created_by_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (int(f.get('academic_year', current_app.config['CURRENT_YEAR'])),
                 int(f.get('term', current_app.config['CURRENT_TERM'])),
                 grade_band, grade_levels,
                 f.get('fee_type','').strip(), float(f.get('amount',0)),
                 1 if f.get('is_optional') else 0,
                 1 if f.get('is_annual') else 0,
                 f.get('description','').strip() or None,
                 f.get('due_date') or None, user['id']))
            db.commit()
            db.close()
            return redirect('/school/fees/structure')
        except Exception as e:
            db.close()
            return render_template('school/fees/structure_form.html',
                error=str(e), grade_bands=GRADE_BANDS,
                active_page='fee_structure', **_ctx(user)), 422
    db.close()
    return render_template('school/fees/structure_form.html',
        grade_bands=GRADE_BANDS,
        active_page='fee_structure', **_ctx(user))

@fee_structure_bp.route('/structure/<int:sid>/toggle', methods=['POST'])
@login_required
@csrf_protect
def fee_structure_toggle(sid):
    user = get_current_user()
    if user['role'] not in ('SUPER_ADMIN','SCHOOL_BURSAR'):
        return redirect('/')
    db = get_db()
    db.execute("UPDATE fee_structures SET is_active = 1-is_active WHERE id=?", (sid,))
    db.commit()
    db.close()
    return redirect('/school/fees/structure')
