import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file if present (no external deps needed)
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    with open(_env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                os.environ.setdefault(key.strip(), val.strip())


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
    DATABASE_PATH = str(BASE_DIR / "database" / "kenhutos.db")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"
    PERMANENT_SESSION_LIFETIME = int(os.environ.get("SESSION_HOURS", "8")) * 3600

    # Institution
    PROJECT_NAME = "KenHut OS"
    PROJECT_TAGLINE = "Church & School Management System"
    VERSION = "1.0.0"
    CHURCH_NAME = os.environ.get("CHURCH_NAME", "Kenhut SDA Church")
    SCHOOL_NAME = os.environ.get("SCHOOL_NAME", "Kenhut School")
    CONFERENCE = os.environ.get("CONFERENCE", "Central Kenya Conference")
    FIELD = os.environ.get("FIELD", "Nairobi Field")
    UNION = "East Central Africa Division"
    LOCATION = os.environ.get("LOCATION", "Kasarani, Nairobi, Kenya")

    # Academic
    CURRENT_YEAR = int(os.environ.get("CURRENT_YEAR", "2025"))
    CURRENT_TERM = int(os.environ.get("CURRENT_TERM", "1"))

    # Runtime
    DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
    
    # Production flag
    @classmethod
    def is_production(cls):
        return os.environ.get("FLASK_ENV", "development") == "production"

    # Role system - granular permissions
    ROLES = {
        'SUPER_ADMIN':       'Super Administrator — full system + audit oversight',
        'ADMIN':             'System Administrator — user management and config',
        'CHURCH_TREASURER':  'Church Treasurer — all church finances; view-only school finance',
        'CHURCH_STAFF':      'Church Staff — member management, events, departments',
        'SCHOOL_BURSAR':     'School Bursar — fee structures, payments, financial reports',
        'SCHOOL_HEAD':       'School Head — all school admin except finance posting',
        'TEACHER':           'Teacher — attendance, assessments, student viewing',
        'PARENT':            'Parent/Guardian — view child profile, fee balance, reports',
        'MEMBER':            'Church Member — view own profile, events, church info',
    }

    # What each role can access (domains)
    CHURCH_ROLES = ('SUPER_ADMIN','ADMIN','CHURCH_TREASURER','CHURCH_STAFF','MEMBER')
    SCHOOL_ROLES = ('SUPER_ADMIN','ADMIN','SCHOOL_BURSAR','SCHOOL_HEAD','TEACHER','PARENT')
    FINANCE_CHURCH = ('SUPER_ADMIN','CHURCH_TREASURER')
    FINANCE_SCHOOL = ('SUPER_ADMIN','SCHOOL_BURSAR')
    FINANCE_CROSS_VIEW = ('CHURCH_TREASURER',)  # Can VIEW school reports, not modify

    # Extended role set v2.0
    ROLES_V2 = {
        'SUPER_ADMIN':          'System overseer — full audit trail',
        'ADMIN':                'System administrator',
        'CHURCH_TREASURER':     'Church finances, remittances, fund requests, quarterly reports',
        'CHURCH_BOARD_MEMBER':  'Church board member — reads quarterly reports, votes on resolutions',
        'DEVELOPMENT_OFFICER':  'Development department — projects, assets, construction',
        'CHURCH_STAFF':         'Member management, events, departments',
        'SCHOOL_BURSAR':        'School fee structures, payments, financial reports',
        'SCHOOL_HEAD':          'School admin — students, teachers, classes',
        'TEACHER':              'Attendance, CBC assessments, student view',
        'PARENT':               'Child profile, fee structure/balance, term reports',
        'MEMBER':               'Own profile, events, church information',
    }

    # SDA Hierarchy for remittances
    SDA_ENTITIES = [
        'Central Kenya Conference',
        'East Kenya Union',
        'East-Central Africa Division',
        'Southern Africa-Indian Ocean Division (SID)',
        'General Conference World Mission',
    ]

    # Fund request categories
    FUND_CATEGORIES = [
        'Operations', 'Ministry Activity', 'Evangelism Campaign',
        'Equipment / Materials', 'Welfare / Assistance', 'Education / Training',
        'Repairs / Maintenance', 'Other'
    ]

    # Development project types
    DEV_PROJECT_TYPES = [
        'Construction', 'Renovation', 'Land Acquisition',
        'Equipment Purchase', 'School Development', 'Furniture',
        'Technology / ICT', 'Vehicle', 'Other'
    ]
