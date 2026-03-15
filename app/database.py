"""
KenHut OS — Database Layer
Flask + SQLite3 direct implementation
"""
import sqlite3
import os
from contextlib import contextmanager
from app.config import Config

def get_db():
    """Get a database connection with row_factory."""
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

@contextmanager
def db_conn():
    """Context manager for database connections."""
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    """Create all database tables."""
    os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)
    with db_conn() as conn:
        conn.executescript(SCHEMA_SQL)

# ── FULL SCHEMA ────────────────────────────────────────────────────────────────
SCHEMA_SQL = """
-- ── USERS ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'MEMBER',
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    last_login TEXT
);

-- ── CHURCH: MEMBERS ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    member_number TEXT UNIQUE NOT NULL,
    first_name TEXT NOT NULL,
    middle_name TEXT,
    last_name TEXT NOT NULL,
    date_of_birth TEXT,
    gender TEXT,
    marital_status TEXT DEFAULT 'Single',
    phone TEXT,
    email TEXT,
    address TEXT,
    id_number TEXT,
    occupation TEXT,
    baptism_date TEXT,
    baptism_church TEXT,
    membership_date TEXT,
    membership_status TEXT DEFAULT 'Active',
    previous_church TEXT,
    transfer_date TEXT,
    spiritual_gifts TEXT,
    ministry_interests TEXT,
    next_of_kin TEXT,
    next_of_kin_phone TEXT,
    next_of_kin_relation TEXT,
    notes TEXT,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

-- ── CHURCH: DEPARTMENTS ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    code TEXT,
    description TEXT,
    meeting_schedule TEXT,
    meeting_venue TEXT,
    icon TEXT DEFAULT '🏛️',
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS department_memberships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id),
    department_id INTEGER NOT NULL REFERENCES departments(id),
    role TEXT DEFAULT 'Member',
    joined_date TEXT,
    is_active INTEGER DEFAULT 1,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS department_activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id INTEGER NOT NULL REFERENCES departments(id),
    title TEXT NOT NULL,
    description TEXT,
    date TEXT NOT NULL,
    time TEXT,
    venue TEXT,
    budget REAL,
    actual_cost REAL,
    attendance_count INTEGER,
    report TEXT,
    status TEXT DEFAULT 'Planned',
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── CHURCH: EVENTS ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    event_type TEXT NOT NULL,
    description TEXT,
    start_date TEXT NOT NULL,
    end_date TEXT,
    venue TEXT,
    preacher TEXT,
    theme TEXT,
    scripture TEXT,
    organizer TEXT,
    expected_attendance INTEGER,
    actual_attendance INTEGER,
    notes TEXT,
    report TEXT,
    status TEXT DEFAULT 'Upcoming',
    created_by_id INTEGER REFERENCES users(id),
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS event_attendances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL REFERENCES events(id),
    member_id INTEGER REFERENCES members(id),
    visitor_name TEXT,
    visitor_phone TEXT,
    notes TEXT,
    recorded_at TEXT DEFAULT (datetime('now'))
);

-- ── CHURCH: DONATIONS ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS donations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_number TEXT UNIQUE NOT NULL,
    member_id INTEGER REFERENCES members(id),
    donor_name TEXT,
    donation_type TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT DEFAULT 'KES',
    payment_method TEXT DEFAULT 'Cash',
    reference_number TEXT,
    donation_date TEXT NOT NULL,
    sabbath_date TEXT,
    notes TEXT,
    is_anonymous INTEGER DEFAULT 0,
    recorded_by_id INTEGER REFERENCES users(id),
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: PARENTS ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS parents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    relationship_type TEXT,
    phone TEXT NOT NULL,
    alt_phone TEXT,
    email TEXT,
    id_number TEXT,
    occupation TEXT,
    address TEXT,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: STUDENTS ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    admission_number TEXT UNIQUE NOT NULL,
    first_name TEXT NOT NULL,
    middle_name TEXT,
    last_name TEXT NOT NULL,
    date_of_birth TEXT,
    gender TEXT,
    birth_certificate_no TEXT,
    nemis_no TEXT,
    admission_date TEXT NOT NULL,
    current_grade TEXT NOT NULL,
    parent_id INTEGER REFERENCES parents(id),
    guardian_name TEXT,
    guardian_phone TEXT,
    guardian_relation TEXT,
    medical_conditions TEXT,
    allergies TEXT,
    blood_group TEXT,
    is_church_member INTEGER DEFAULT 0,
    church_name TEXT,
    is_active INTEGER DEFAULT 1,
    withdrawal_date TEXT,
    withdrawal_reason TEXT,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: TEACHERS ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS teachers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    employee_number TEXT UNIQUE NOT NULL,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    tsc_number TEXT,
    qualification TEXT,
    specialization TEXT,
    hire_date TEXT,
    is_active INTEGER DEFAULT 1,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: CLASSROOMS ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS classrooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    grade_level TEXT NOT NULL,
    stream TEXT,
    academic_year INTEGER NOT NULL,
    class_teacher_id INTEGER REFERENCES teachers(id),
    room_number TEXT,
    capacity INTEGER,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS class_enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    classroom_id INTEGER NOT NULL REFERENCES classrooms(id),
    academic_year INTEGER NOT NULL,
    term INTEGER NOT NULL,
    enrollment_date TEXT NOT NULL,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: LEARNING AREAS (CBC) ─────────────────────────────────
CREATE TABLE IF NOT EXISTS learning_areas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    code TEXT,
    grade_levels TEXT,
    description TEXT,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS subject_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    classroom_id INTEGER NOT NULL REFERENCES classrooms(id),
    teacher_id INTEGER NOT NULL REFERENCES teachers(id),
    learning_area_id INTEGER NOT NULL REFERENCES learning_areas(id),
    academic_year INTEGER NOT NULL,
    term INTEGER NOT NULL,
    periods_per_week INTEGER,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: ATTENDANCE ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS attendances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    classroom_id INTEGER NOT NULL REFERENCES classrooms(id),
    date TEXT NOT NULL,
    status TEXT DEFAULT 'Present',
    remarks TEXT,
    recorded_by_id INTEGER REFERENCES users(id),
    recorded_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: ACADEMIC TERMS ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS academic_terms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    academic_year INTEGER NOT NULL,
    term_number INTEGER NOT NULL,
    name TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    opening_day TEXT,
    closing_day TEXT,
    is_current INTEGER DEFAULT 0,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: FEES ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS fee_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_number TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL REFERENCES students(id),
    academic_year INTEGER NOT NULL,
    term INTEGER NOT NULL,
    fee_type TEXT NOT NULL,
    amount_due REAL NOT NULL,
    amount_paid REAL NOT NULL,
    balance REAL NOT NULL,
    payment_date TEXT NOT NULL,
    payment_method TEXT DEFAULT 'Cash',
    reference_number TEXT,
    status TEXT DEFAULT 'Paid',
    remarks TEXT,
    recorded_by_id INTEGER REFERENCES users(id),
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── SCHOOL: CBC ASSESSMENTS ──────────────────────────────────────
CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    classroom_id INTEGER NOT NULL REFERENCES classrooms(id),
    learning_area_id INTEGER NOT NULL REFERENCES learning_areas(id),
    academic_year INTEGER NOT NULL,
    term INTEGER NOT NULL,
    strand TEXT,
    sub_strand TEXT,
    assessment_type TEXT,
    assessment_date TEXT,
    performance_level TEXT,
    score REAL,
    max_score REAL,
    teacher_observation TEXT,
    areas_of_strength TEXT,
    areas_for_improvement TEXT,
    teacher_comment TEXT,
    recorded_by_id INTEGER REFERENCES users(id),
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

-- ── INDEXES ──────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_members_status ON members(membership_status);
CREATE INDEX IF NOT EXISTS idx_members_name ON members(last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_donations_date ON donations(donation_date);
CREATE INDEX IF NOT EXISTS idx_donations_type ON donations(donation_type);
CREATE INDEX IF NOT EXISTS idx_students_grade ON students(current_grade);
CREATE INDEX IF NOT EXISTS idx_attendances_date ON attendances(date);
CREATE INDEX IF NOT EXISTS idx_fee_payments_student ON fee_payments(student_id);
CREATE INDEX IF NOT EXISTS idx_assessments_student ON assessments(student_id);


-- ── FEE STRUCTURES (managed by School Bursar) ────────────────────
CREATE TABLE IF NOT EXISTS fee_structures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    academic_year INTEGER NOT NULL,
    term INTEGER NOT NULL,
    grade_band TEXT NOT NULL,        -- 'PP', 'Lower Primary', 'Upper Primary', 'JSS'
    grade_levels TEXT NOT NULL,      -- comma-separated grade levels this applies to
    fee_type TEXT NOT NULL,
    amount REAL NOT NULL,
    is_optional INTEGER DEFAULT 0,   -- optional fees (uniform, trips, etc.)
    is_annual INTEGER DEFAULT 0,     -- paid once per year not per term
    description TEXT,
    due_date TEXT,
    created_by_id INTEGER REFERENCES users(id),
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_fee_structures_year ON fee_structures(academic_year, term);

-- ── STUDENT FEE BALANCES (view helper - actual balance per student per term) ─
CREATE TABLE IF NOT EXISTS student_fee_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    academic_year INTEGER NOT NULL,
    term INTEGER NOT NULL,
    total_expected REAL DEFAULT 0,
    total_paid REAL DEFAULT 0,
    balance REAL DEFAULT 0,
    last_updated TEXT DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_student_account ON student_fee_accounts(student_id, academic_year, term);

-- ── TREASURER CROSS-DOMAIN READ LOG ──────────────────────────────
-- Tracks when church treasurer views school finance reports (read-only access)
CREATE TABLE IF NOT EXISTS treasurer_access_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    accessed_resource TEXT NOT NULL,
    ip_address TEXT,
    accessed_at TEXT DEFAULT (datetime('now'))
);


-- ════════════════════════════════════════════════════════════════════
-- CHURCH BOARD
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS church_board (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER REFERENCES members(id),
    position TEXT NOT NULL,          -- 'Chairman','Vice-Chairman','Secretary','Treasurer','Elder','Department Head','Deacon','Pastor'
    department_id INTEGER REFERENCES departments(id),  -- which dept they head
    appointed_date TEXT,
    term_end_date TEXT,
    is_active INTEGER DEFAULT 1,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS board_meetings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    meeting_type TEXT NOT NULL,      -- 'Quarterly Board','Annual','Special','Extraordinary'
    quarter INTEGER,                 -- 1,2,3,4
    year INTEGER,
    meeting_date TEXT NOT NULL,
    venue TEXT,
    agenda TEXT,
    minutes TEXT,                    -- Full minutes text / summary
    status TEXT DEFAULT 'Planned',   -- 'Planned','Completed','Cancelled'
    presided_by_id INTEGER REFERENCES users(id),
    secretary_id INTEGER REFERENCES users(id),
    quorum_present INTEGER DEFAULT 0,
    created_by_id INTEGER REFERENCES users(id),
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_board_meetings_year ON board_meetings(year, quarter);

CREATE TABLE IF NOT EXISTS board_resolutions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    meeting_id INTEGER NOT NULL REFERENCES board_meetings(id),
    resolution_number TEXT,
    description TEXT NOT NULL,
    proposed_by TEXT,               -- name of proposer
    seconded_by TEXT,
    status TEXT DEFAULT 'Passed',   -- 'Passed','Failed','Tabled','Deferred'
    action_required TEXT,
    responsible_id INTEGER REFERENCES members(id),
    due_date TEXT,
    completion_date TEXT,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ════════════════════════════════════════════════════════════════════
-- TREASURY: FUND REQUESTS & DISBURSEMENTS
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS fund_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_number TEXT UNIQUE,
    department_id INTEGER NOT NULL REFERENCES departments(id),
    requested_by_id INTEGER REFERENCES users(id),  -- dept head / member
    purpose TEXT NOT NULL,
    description TEXT,
    amount_requested REAL NOT NULL,
    amount_approved REAL,
    category TEXT,                   -- 'Operations','Ministry','Event','Equipment','Welfare'
    urgency TEXT DEFAULT 'Normal',   -- 'Normal','Urgent','Emergency'
    status TEXT DEFAULT 'Pending',   -- 'Pending','Under Review','Approved','Rejected','Disbursed','Cancelled'
    reviewed_by_id INTEGER REFERENCES users(id),
    review_date TEXT,
    review_notes TEXT,
    approved_by_id INTEGER REFERENCES users(id),
    approval_date TEXT,
    supporting_docs TEXT,            -- comma-separated doc names
    quarter INTEGER,
    year INTEGER,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_fund_req_status ON fund_requests(status, year, quarter);

CREATE TABLE IF NOT EXISTS fund_disbursements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disbursement_number TEXT UNIQUE,
    request_id INTEGER REFERENCES fund_requests(id),
    department_id INTEGER NOT NULL REFERENCES departments(id),
    purpose TEXT NOT NULL,
    amount REAL NOT NULL,
    payment_method TEXT DEFAULT 'Cash',  -- 'Cash','M-Pesa','Bank Transfer','Cheque'
    reference_number TEXT,
    recipient_name TEXT,
    disbursed_by_id INTEGER REFERENCES users(id),  -- treasurer
    disbursement_date TEXT NOT NULL,
    receipt_confirmed INTEGER DEFAULT 0,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ════════════════════════════════════════════════════════════════════
-- SDA HIERARCHY REMITTANCES
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS sda_remittances (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    remittance_number TEXT UNIQUE,
    remittance_type TEXT NOT NULL,   -- 'Tithe to Conference','Union Investment','Division Projects','Conference Budget','Mission Offerings'
    recipient_entity TEXT NOT NULL,  -- 'Central Kenya Conference','East Kenya Union','EAD','SID'
    amount REAL NOT NULL,
    period_month INTEGER,
    period_year INTEGER,
    payment_method TEXT DEFAULT 'Bank Transfer',
    reference_number TEXT,
    sent_by_id INTEGER REFERENCES users(id),  -- treasurer
    sent_date TEXT NOT NULL,
    confirmed_date TEXT,
    status TEXT DEFAULT 'Sent',      -- 'Pending','Sent','Confirmed','Failed'
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_remittances_period ON sda_remittances(period_year, period_month);

-- ════════════════════════════════════════════════════════════════════
-- EVENT FINANCIALS & ACTIVITIES
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS event_activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL REFERENCES events(id),
    title TEXT NOT NULL,
    activity_type TEXT,              -- 'Sermon','Baptism','Prayer','Music','Appeal','Outreach','Feeding','Medical'
    scheduled_date TEXT,
    scheduled_time TEXT,
    duration_minutes INTEGER,
    responsible_person TEXT,
    status TEXT DEFAULT 'Planned',
    notes TEXT,
    actual_attendance INTEGER,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS event_budget (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL REFERENCES events(id),
    category TEXT NOT NULL,          -- 'Venue','Transport','Equipment','Meals','Marketing','Welfare','Honorarium','Other'
    description TEXT NOT NULL,
    budgeted_amount REAL NOT NULL,
    actual_amount REAL DEFAULT 0,
    payment_status TEXT DEFAULT 'Pending', -- 'Pending','Paid','Waived'
    paid_by_id INTEGER REFERENCES users(id),
    paid_date TEXT,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS event_income (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL REFERENCES events(id),
    income_type TEXT NOT NULL,       -- 'Offering','Pledge','Donation','Registration','Other'
    description TEXT,
    amount REAL NOT NULL,
    collected_date TEXT,
    collected_by_id INTEGER REFERENCES users(id),
    payment_method TEXT DEFAULT 'Cash',
    reference_number TEXT,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ════════════════════════════════════════════════════════════════════
-- DEVELOPMENT DEPARTMENT
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS development_projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_number TEXT UNIQUE,
    title TEXT NOT NULL,
    project_type TEXT NOT NULL,      -- 'Construction','Renovation','Land Acquisition','Equipment','School Development','Other'
    domain TEXT DEFAULT 'Church',    -- 'Church','School','Both'
    description TEXT,
    total_budget REAL,
    amount_raised REAL DEFAULT 0,
    amount_spent REAL DEFAULT 0,
    start_date TEXT,
    target_completion TEXT,
    actual_completion TEXT,
    status TEXT DEFAULT 'Planning',  -- 'Planning','Fundraising','In Progress','Completed','On Hold','Cancelled'
    project_manager_id INTEGER REFERENCES members(id),
    approved_by_meeting_id INTEGER REFERENCES board_meetings(id),
    location TEXT,
    contractor TEXT,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_dev_projects_status ON development_projects(status);

CREATE TABLE IF NOT EXISTS development_expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES development_projects(id),
    expense_number TEXT,
    category TEXT NOT NULL,          -- 'Materials','Labour','Professional Fees','Land','Equipment','Other'
    description TEXT NOT NULL,
    amount REAL NOT NULL,
    vendor_name TEXT,
    payment_method TEXT DEFAULT 'Bank Transfer',
    reference_number TEXT,
    expense_date TEXT NOT NULL,
    receipt_number TEXT,
    approved_by_id INTEGER REFERENCES users(id),
    paid_by_id INTEGER REFERENCES users(id),
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS development_contributions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES development_projects(id),
    contributor_type TEXT DEFAULT 'Member',  -- 'Member','External','Board','Anonymous','Organization'
    member_id INTEGER REFERENCES members(id),
    contributor_name TEXT,
    amount REAL NOT NULL,
    payment_method TEXT DEFAULT 'M-Pesa',
    reference_number TEXT,
    contribution_date TEXT NOT NULL,
    recorded_by_id INTEGER REFERENCES users(id),
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ════════════════════════════════════════════════════════════════════
-- MEMBER SELF-SIGNUP & REGISTRATION REQUESTS
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS registration_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_token TEXT UNIQUE,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT,
    phone TEXT NOT NULL,
    gender TEXT,
    date_of_birth TEXT,
    address TEXT,
    registration_type TEXT DEFAULT 'New Member', -- 'New Member','Transfer In','Returning Member','Parent','Staff'
    previous_church TEXT,           -- for transfers
    baptism_date TEXT,
    message TEXT,                   -- why they want to join
    status TEXT DEFAULT 'Pending',  -- 'Pending','Approved','Rejected','Duplicate'
    reviewed_by_id INTEGER REFERENCES users(id),
    review_date TEXT,
    review_notes TEXT,
    created_member_id INTEGER REFERENCES members(id),
    ip_address TEXT,
    submitted_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_reg_requests_status ON registration_requests(status);

-- ════════════════════════════════════════════════════════════════════
-- 2FA / PASSWORD RESET TOKENS
-- ════════════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS auth_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    phone TEXT,                     -- for lookup without knowing user_id
    email TEXT,
    token_hash TEXT NOT NULL,       -- hashed 6-digit OTP
    token_type TEXT NOT NULL,       -- 'PASSWORD_RESET','EMAIL_VERIFY','2FA_LOGIN'
    expires_at TEXT NOT NULL,
    used_at TEXT,
    is_used INTEGER DEFAULT 0,
    attempts INTEGER DEFAULT 0,     -- failed verification attempts
    ip_address TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_auth_tokens_phone ON auth_tokens(phone, token_type, is_used);


-- ── USER PERMISSIONS (Super Admin assigns granular access) ────────────────
CREATE TABLE IF NOT EXISTS user_permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    permission TEXT NOT NULL,     -- e.g. 'view_school_finance','edit_church_donations'
    granted_by_id INTEGER REFERENCES users(id),
    granted_at TEXT DEFAULT (datetime('now')),
    UNIQUE(user_id, permission)
);
CREATE INDEX IF NOT EXISTS idx_user_perms ON user_permissions(user_id);

-- ── AUDIT LOG ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    details TEXT,
    ip_address TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- ── ADDITIONAL PRODUCTION INDEXES ────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_donations_member ON donations(member_id);
CREATE INDEX IF NOT EXISTS idx_fee_term_year ON fee_payments(academic_year, term);
CREATE INDEX IF NOT EXISTS idx_fee_status ON fee_payments(status);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_logs(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_class_enrollments_class ON class_enrollments(classroom_id);
CREATE INDEX IF NOT EXISTS idx_attendances_student ON attendances(student_id);
CREATE INDEX IF NOT EXISTS idx_dept_memberships_member ON department_memberships(member_id);
"""


def get_db_wrapped():
    """Get a db connection where fetchone/fetchall return RowProxies."""
    from app.utils.row_proxy import RowProxy, wrap, wrap_list

    class WrappedCursor:
        def __init__(self, cursor):
            self._c = cursor

        def fetchone(self):
            r = self._c.fetchone()
            if r is None:
                return None
            w = wrap(r)
            # Support [0] indexing for last_insert_rowid() etc
            w._raw = r
            return w

        def fetchall(self):
            return wrap_list(self._c.fetchall())

        def __iter__(self):
            return (wrap(r) for r in self._c)

    class WrappedConn:
        def __init__(self, conn):
            self._conn = conn

        def execute(self, sql, params=()):
            cur = self._conn.execute(sql, params)
            return WrappedCursor(cur)

        def executescript(self, sql):
            return self._conn.executescript(sql)

        def commit(self):
            return self._conn.commit()

        def rollback(self):
            return self._conn.rollback()

        def close(self):
            return self._conn.close()

    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return WrappedConn(conn)
