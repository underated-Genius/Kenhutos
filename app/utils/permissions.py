"""
KenHut OS — Granular Permissions System
Super Admin assigns specific rights to users, overriding or extending their base role.
"""

# All available permissions, grouped by domain
PERMISSIONS = {
    '🏛 Church — Administration': [
        ('view_church_members',    'View church member profiles'),
        ('edit_church_members',    'Add/edit/deactivate members'),
        ('view_church_events',     'View events and activities'),
        ('edit_church_events',     'Create and manage events'),
        ('view_departments',       'View department info and members'),
        ('edit_departments',       'Manage departments and membership'),
        ('view_church_board',      'View board composition and meetings'),
        ('edit_church_board',      'Manage board, meetings, resolutions'),
    ],
    '💰 Church — Finance (Treasury)': [
        ('view_church_donations',  'View offerings and tithe records'),
        ('edit_church_donations',  'Record and edit donations'),
        ('view_church_treasury',   'View treasury dashboard and reports'),
        ('edit_fund_requests',     'Submit fund requests'),
        ('approve_fund_requests',  'Approve/reject fund requests (Treasurer only)'),
        ('edit_disbursements',     'Record fund disbursements'),
        ('edit_sda_remittances',   'Record SDA hierarchy remittances'),
        ('view_quarterly_reports', 'View quarterly board financial reports'),
        ('edit_quarterly_reports', 'Compile and present quarterly reports'),
    ],
    '🏗 Development': [
        ('view_development',       'View development projects and progress'),
        ('edit_development',       'Create/update projects, expenses, contributions'),
    ],
    '🏫 School — Administration': [
        ('view_school_students',   'View student profiles and enrollment'),
        ('edit_school_students',   'Enroll and edit students'),
        ('view_school_classes',    'View classrooms and teacher assignments'),
        ('edit_school_classes',    'Manage classrooms'),
        ('view_school_teachers',   'View teacher profiles'),
        ('edit_school_teachers',   'Manage teacher records'),
        ('view_attendance',        'View attendance records'),
        ('edit_attendance',        'Mark and edit attendance'),
        ('view_assessments',       'View CBC assessments'),
        ('edit_assessments',       'Record CBC assessments'),
    ],
    '💳 School — Finance (Bursar)': [
        ('view_school_finance',    'View school fee payments and reports'),
        ('edit_school_finance',    'Record fee payments'),
        ('edit_fee_structure',     'Post and modify fee structures'),
        ('view_fee_structure',     'View the published fee structure'),
        ('view_school_finance_summary', 'View aggregate school finance (Treasurer read-only)'),
    ],
    '⚙ System': [
        ('manage_users',           'Create and deactivate users'),
        ('assign_permissions',     'Assign/revoke user permissions (Super Admin)'),
        ('view_audit_log',         'View system audit trail'),
        ('approve_registrations',  'Review and approve member signup requests'),
        ('import_data',            'Import member/student data from CSV'),
    ],
}

# Default permissions bundled with each role (additive baseline)
ROLE_DEFAULT_PERMISSIONS = {
    'SUPER_ADMIN': [p for group in PERMISSIONS.values() for p, _ in group],  # All
    'ADMIN': [
        'view_church_members','edit_church_members','view_church_events','edit_church_events',
        'view_departments','edit_departments','view_church_board','edit_church_board',
        'view_church_donations','view_church_treasury','view_quarterly_reports',
        'view_school_students','edit_school_students','view_school_classes','edit_school_classes',
        'view_school_teachers','edit_school_teachers','view_attendance',
        'view_fee_structure','view_school_finance',
        'view_development',
        'manage_users','approve_registrations','import_data',
    ],
    'CHURCH_TREASURER': [
        'view_church_members',
        'view_church_events',
        'view_departments',
        'view_church_board','edit_church_board',
        'view_church_donations','edit_church_donations',
        'view_church_treasury','edit_fund_requests','approve_fund_requests',
        'edit_disbursements','edit_sda_remittances',
        'view_quarterly_reports','edit_quarterly_reports',
        'view_development',
        # Cross-domain: Treasurer CAN see school finance but CANNOT edit
        'view_school_finance_summary',
        'view_fee_structure',
    ],
    'CHURCH_BOARD_MEMBER': [
        'view_church_members','view_church_events','view_departments',
        'view_church_board','view_church_donations','view_church_treasury',
        'view_quarterly_reports','view_development',
        'view_school_finance_summary',  # Board members see the quarterly school summary
    ],
    'DEVELOPMENT_OFFICER': [
        'view_church_members','view_church_events',
        'view_church_board','view_quarterly_reports',
        'view_development','edit_development',
        'edit_fund_requests',
    ],
    'CHURCH_STAFF': [
        'view_church_members','edit_church_members',
        'view_church_events','edit_church_events',
        'view_departments','edit_departments',
        'view_church_board',
        'edit_fund_requests',
    ],
    'SCHOOL_BURSAR': [
        'view_school_students',
        'view_school_classes',
        'view_school_finance','edit_school_finance',
        'edit_fee_structure','view_fee_structure',
        'view_attendance',
    ],
    'SCHOOL_HEAD': [
        'view_school_students','edit_school_students',
        'view_school_classes','edit_school_classes',
        'view_school_teachers','edit_school_teachers',
        'view_attendance','edit_attendance',
        'view_assessments',
        'view_school_finance','view_fee_structure',
    ],
    'TEACHER': [
        'view_school_students',
        'view_school_classes',
        'view_attendance','edit_attendance',
        'view_assessments','edit_assessments',
        'view_fee_structure',
    ],
    'PARENT': [
        'view_fee_structure',
    ],
    'MEMBER': [],
}


def get_user_permissions(db, user_id: int, role: str) -> set:
    """
    Return effective permissions for a user.
    = role defaults UNION any granted extras MINUS any revoked ones.
    Super Admin always gets everything.
    """
    if role == 'SUPER_ADMIN':
        return set(p for group in PERMISSIONS.values() for p, _ in group)

    # Start with role defaults
    effective = set(ROLE_DEFAULT_PERMISSIONS.get(role, []))

    # Add explicitly granted extras
    rows = db.execute(
        "SELECT permission FROM user_permissions WHERE user_id=?", (user_id,)
    ).fetchall()
    for r in rows:
        perm = r['permission'] if hasattr(r, 'keys') else r[0]
        if perm.startswith('-'):
            effective.discard(perm[1:])  # revoke prefix '-'
        else:
            effective.add(perm)

    return effective


def has_permission(db, user_id: int, role: str, permission: str) -> bool:
    return permission in get_user_permissions(db, user_id, role)
