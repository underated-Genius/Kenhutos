# KenHut OS — Church & School ERP

**Production-grade management system for Kenhut SDA Church & Kenhut School**
*Kasarani, Nairobi, Kenya*

---

## Overview

KenHut OS is a fully offline, self-hosted institutional ERP platform serving two organisations under one integrated system:

| Domain | Institution |
|--------|-------------|
| ⛪ Church | Kenhut Seventh-day Adventist Church — Kasarani |
| 🏫 School | Kenhut School — CBC (Competency Based Curriculum) |

Built with **Flask + SQLite3** — runs entirely offline with no cloud dependencies.

---

## Features

### Church Management
- **Member Registry** — full SDA membership records: baptism dates, transfer history, spiritual gifts, emergency contacts
- **Departments** — all 15 SDA departments (Sabbath School, AY, Pathfinders, Women's Ministries, etc.) with member assignments and activities
- **Events** — Sabbath services, evangelism, baptisms, board meetings, community outreach — with attendance tracking
- **Donations** — Tithe, Combined Budget, Local Church, Sabbath School, Building Fund, Evangelism, Welfare, and more — M-Pesa / Cash / Bank
- **Financial Reports** — monthly donation trends, breakdown by type, year-over-year analysis

### School Management (CBC)
- **Student Enrollment** — admission records, NEMIS numbers, guardian contacts, medical notes
- **Classes** — PP1 through JSS1, teacher assignments, student enrollment
- **Teachers** — TSC numbers, qualifications, class assignments
- **Daily Attendance** — per-class marking with bulk actions, monthly reports
- **Fee Management** — structured fees by grade (Tuition, Lunch, Activity Fee, Books), M-Pesa tracking, outstanding balance reports
- **CBC Assessments** — performance levels (EE/ME/AE/BE), teacher observations, strand/sub-strand tracking, class report generation

### System
- **Dashboard** — unified overview of both domains: member counts, student stats, upcoming events, recent donations, fee outstanding
- **User Roles** — ADMIN, CHURCH_STAFF, SCHOOL_HEAD, TEACHER, MEMBER, PARENT
- **Audit Trail** — recorded_by tracking on all financial transactions
- **Offline-first** — SQLite database, no internet required after installation

---

## Requirements

- **Python 3.9+**
- **Flask 3.x** (and Werkzeug — both included with most Python installations)
- No other external dependencies

Check what you have:
```bash
python3 --version
python3 -c "import flask; print(flask.__version__)"
```

If Flask is not installed:
```bash
pip install flask
```

---

## Installation

### 1. Clone / Download

```bash
# If cloning from repository
git clone <repo-url> kenhutos
cd kenhutos

# Or extract from ZIP
unzip kenhutos.zip
cd kenhutos
```

### 2. Initialise & Seed

```bash
python3 run.py --seed
```

This creates the SQLite database at `database/kenhutos.db` and populates it with:
- 9 system users (admin, pastor, teachers, etc.)
- 14 SDA church departments
- 60 church members with department assignments
- 8 scheduled church events
- 252 donation records (Jan–Mar 2025)
- 5 teachers, 9 classrooms
- 85 enrolled students with class assignments
- 264 fee payment records with realistic statuses

### 3. Run

```bash
python3 run.py
```

Open your browser: **http://127.0.0.1:5000**

---

## Default Login Accounts

| Role | Username | Password |
|------|----------|----------|
| Admin | `admin` | `Admin@2025` |
| Pastor / Church Staff | `pastor.david` | `Church@2025` |
| Elder | `elder.peter` | `Church@2025` |
| Head Teacher | `head.sarah` | `School@2025` |
| Teacher (Grace) | `teacher.grace` | `Teacher@2025` |
| Teacher (John) | `teacher.john` | `Teacher@2025` |
| Parent | `parent.james` | `Parent@2025` |

> **Security note:** Change all passwords before using in production. Use Admin → Users → Reset Password.

---

## Project Structure

```
kenhutos/
│
├── main.py                      # Flask application factory
├── run.py                       # CLI runner (start / seed / reset)
├── requirements.txt             # Python dependencies
│
├── app/
│   ├── config.py                # Institution settings
│   ├── database.py              # SQLite schema + connection management
│   │
│   ├── blueprints/              # Route handlers (Flask Blueprints)
│   │   ├── auth.py              # Login / logout
│   │   ├── dashboard.py         # Main dashboard
│   │   ├── admin.py             # User management
│   │   ├── church/
│   │   │   ├── members.py       # Church member CRUD
│   │   │   ├── donations.py     # Donation recording & reports
│   │   │   └── events_depts.py  # Events + Departments
│   │   └── school/
│   │       └── school.py        # Students, Fees, Attendance,
│   │                            # Assessments, Classes, Teachers
│   │
│   ├── utils/
│   │   ├── auth.py              # Password hashing, session, decorators
│   │   ├── helpers.py           # Formatting, stats queries
│   │   └── row_proxy.py         # SQLite Row → attribute access proxy
│   │
│   ├── templates/               # Jinja2 HTML templates
│   │   ├── base.html            # Master layout with sidebar nav
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── church/
│   │   │   ├── members/
│   │   │   ├── departments/
│   │   │   ├── events/
│   │   │   └── donations/
│   │   ├── school/
│   │   │   ├── students/
│   │   │   ├── teachers/
│   │   │   ├── classes/
│   │   │   ├── attendance/
│   │   │   ├── fees/
│   │   │   └── assessments/
│   │   └── errors/
│   │
│   └── static/
│       ├── css/main.css         # Design system (CSS variables, components)
│       └── js/main.js           # UI interactions, Chart.js initialisation
│
├── database/                    # SQLite database (auto-created)
│   └── kenhutos.db
│
└── scripts/
    └── seed.py                  # Data seeder entry point
```

---

## Technical Architecture

### Stack Decision

| Layer | Choice | Reason |
|-------|--------|--------|
| Framework | Flask | Lightweight, stable, zero external compile deps |
| Database | SQLite3 | Single file, no server, portable, offline-capable |
| Templating | Jinja2 | Bundled with Flask, server-side rendering |
| Auth | Werkzeug scrypt | Built into Flask ecosystem |
| Charts | Chart.js CDN | Falls back gracefully if offline |
| CSS | Pure CSS (no framework) | No build step, fully customisable |

### Why Flask over FastAPI/Django?

Given the offline constraint and the server environment (Ubuntu, Python 3.12, no pip access to internet), Flask was the pragmatic choice:
- Already installed system-wide
- Werkzeug provides robust password hashing (scrypt)
- Jinja2 provides full-featured server-side templating
- SQLite3 is Python's built-in — no ORM, no migrations, maximum portability

### Database Design

All tables use SQLite with:
- `PRAGMA foreign_keys = ON` — enforced referential integrity
- `PRAGMA journal_mode = WAL` — concurrent read/write performance
- Denormalised query aliases (e.g. `member_name` via JOIN) to avoid N+1 queries
- Indexed on high-frequency query columns (status, dates, grade)

### RowProxy Pattern

SQLite's `sqlite3.Row` doesn't support attribute access (`.column_name`). KenHut OS uses a lightweight `RowProxy` wrapper that provides:
- Dict access: `row['column']`
- Attribute access: `row.column`
- Computed properties: `row.full_name`, `row.initials`, `row.age`

This keeps templates clean and natural without an ORM.

---

## SDA Church Operational Context

KenHut OS is designed around how SDA churches actually operate in Kenya:

**Governance hierarchy reflected:**
- Union (East Central Africa Division)
- Conference (Central Kenya Conference)
- Field (Nairobi Field)
- Local Church (Kenhut SDA Church)

**Kenya-specific features:**
- M-Pesa payment method on all financial forms
- Phone number validation for Kenyan prefixes (07xx, 011x)
- Member numbers in KH-XXXXX format
- SDA-specific offering types (Tithe, Combined Budget, Investment, etc.)
- Baptism-based membership tracking (no christening/infant membership)

---

## CBC School Context

The school module follows the Kenya Competency Based Curriculum (CBC) as mandated by KICD:

**Grade structure implemented:**
- Pre-Primary: PP1, PP2
- Lower Primary: Grade 1–3
- Upper Primary: Grade 4–6
- Junior Secondary: JSS 1–3

**CBC assessment framework:**
- Performance levels: EE (Exceeds Expectation), ME (Meets Expectation), AE (Approaches Expectation), BE (Below Expectation)
- Teacher observations as primary evidence (not percentage marks)
- Strand and sub-strand tracking within learning areas
- Term-based (Term 1, 2, 3) academic calendar

**Kenya-specific school fields:**
- NEMIS number (National Education Management Information System)
- TSC number for teachers (Teachers Service Commission)
- Admission number format: KHS/YEAR/XXXX

---

## Configuration

Edit `app/config.py` to customise for your institution:

```python
CHURCH_NAME = "Kenhut SDA Church"
SCHOOL_NAME = "Kenhut School"
CONFERENCE = "Central Kenya Conference"
FIELD = "Nairobi Field"
LOCATION = "Kasarani, Nairobi, Kenya"
CURRENT_YEAR = 2025
CURRENT_TERM = 1
```

To run on a different port or allow network access:
```bash
python3 run.py --host 0.0.0.0 --port 8080
```

---

## Backup

The entire database is a single file. Back it up simply:
```bash
cp database/kenhutos.db database/kenhutos_backup_$(date +%Y%m%d).db
```

---

## Security Notes

- Sessions use signed cookies (itsdangerous via Flask)
- Passwords use Werkzeug scrypt (stronger than bcrypt)
- CSRF protection via session-signed forms
- SQL injection prevention via parameterised queries throughout
- Role-based access control on every route
- HTTP-only session cookies

---

## Roadmap / Extensibility

The modular Blueprint architecture makes it straightforward to add:
- SMS notifications via Africa's Talking (Kenyan provider)
- PDF report generation (receipts, term reports, membership certificates)
- Parent portal (read-only access to fee status and CBC reports)
- Bulk import via CSV (members, students)
- WhatsApp integration for fee reminders

---

*KenHut OS v1.0 — Built for Kenhut SDA Church & School, Kasarani, Nairobi, Kenya*
