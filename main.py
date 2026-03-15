"""
KenHut OS — Production Flask Application
Kenhut SDA Church & School Management System
Kasarani, Nairobi, Kenya

Stack: Flask + SQLite3 + Jinja2 (fully offline, zero external dependencies beyond Flask)
"""
import os
from datetime import datetime
from flask import Flask, render_template, request, g
from app.config import Config
from app.utils.helpers import format_kes, format_date_ke


def create_app():
    app = Flask(__name__,
                template_folder='app/templates',
                static_folder='app/static')

    # ── Configuration ─────────────────────────────────────────────────────────
    app.secret_key = Config.SECRET_KEY
    app.permanent_session_lifetime = Config.PERMANENT_SESSION_LIFETIME
    for key in dir(Config):
        if not key.startswith('_') and not callable(getattr(Config, key)):
            app.config[key] = getattr(Config, key)
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['SESSION_COOKIE_SECURE'] = Config.is_production()
    app.config['SESSION_COOKIE_NAME'] = 'kenhutos_session'

    # ── Logging ───────────────────────────────────────────────────────────────
    from app.utils.logger import setup_logger
    setup_logger(app)

    # ── Jinja2 globals & filters ──────────────────────────────────────────────
    app.jinja_env.filters['kes'] = format_kes
    app.jinja_env.filters['date_ke'] = format_date_ke
    from app.utils.csrf import generate_csrf_token

    @app.template_global()
    def csrf_token():
        return generate_csrf_token()

    @app.template_global()
    def is_admin_role(role): return role == 'ADMIN'

    @app.template_global()
    def is_staff_role(role):
        return role in ('ADMIN', 'CHURCH_STAFF', 'SCHOOL_HEAD', 'TEACHER')

    @app.template_global()
    def now(): return datetime.now()

    # ── Security headers ──────────────────────────────────────────────────────
    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if 'text/html' in response.content_type:
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
        return response

    @app.before_request
    def load_current_user():
        g.user = None
        if request.endpoint and request.endpoint not in ('auth.login', 'static', 'health'):
            from app.utils.auth import get_current_user
            g.user = get_current_user()

    # ── Blueprints ────────────────────────────────────────────────────────────
    from app.blueprints.church.board import board_bp
    from app.blueprints.church.treasury import treasury_bp
    from app.blueprints.church.development import dev_bp
    from app.blueprints.auth import bp as auth_bp
    from app.blueprints.dashboard import bp as dash_bp, treasurer_bp
    from app.blueprints.admin import bp as admin_bp
    from app.blueprints.church.members import bp as members_bp
    from app.blueprints.church.donations import bp as donations_bp
    from app.blueprints.church.events_depts import events_bp, depts_bp
    from app.blueprints.school.school import (
        students_bp, fees_bp, attendance_bp, assessments_bp, classes_bp, fee_structure_bp
    )
    app.register_blueprint(auth_bp)
    app.register_blueprint(treasurer_bp)
    app.register_blueprint(board_bp)
    app.register_blueprint(treasury_bp)
    app.register_blueprint(dev_bp)
    app.register_blueprint(dash_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(members_bp)
    app.register_blueprint(donations_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(depts_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(fees_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(assessments_bp)
    app.register_blueprint(classes_bp)
    app.register_blueprint(fee_structure_bp)

    # ── Error handlers ────────────────────────────────────────────────────────
    @app.errorhandler(400)
    def bad_request(e):
        app.logger.warning(f"400 Bad Request: {request.path}")
        return render_template('errors/400.html'), 400

    @app.errorhandler(403)
    def forbidden(e):
        app.logger.warning(f"403 Forbidden: {request.path} from {request.remote_addr}")
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(e): return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        app.logger.error(f"500 Error: {request.path} — {e}", exc_info=True)
        return render_template('errors/500.html'), 500


    # ── Super Admin Audit Log ─────────────────────────────────────────────────
    @app.route('/admin/audit')
    def audit_log():
        from app.utils.auth import get_current_user
        from app.database import get_db_wrapped as _get_db
        from flask import render_template, redirect, request as _req
        user = get_current_user()
        if not user or user['role'] != 'SUPER_ADMIN':
            return redirect('/')
        db = _get_db()
        page = int(_req.args.get('page', 1))
        per_page = 50
        total = db.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
        logs = db.execute(
            "SELECT al.*, u.full_name as user_name, u.role as user_role "
            "FROM audit_logs al LEFT JOIN users u ON al.user_id=u.id "
            "ORDER BY al.created_at DESC LIMIT ? OFFSET ?",
            (per_page, (page-1)*per_page)
        ).fetchall()
        db.close()
        initials = ''.join(p[0] for p in (user['full_name'] or '').split() if p)[:2].upper()
        return render_template('admin/audit.html',
            user=user, user_initials=initials,
            logs=logs, page=page,
            total_pages=(total+per_page-1)//per_page,
            active_page='audit_log')

    # ── Health endpoint ───────────────────────────────────────────────────────
    @app.route('/health')
    def health():
        from flask import jsonify
        from app.database import get_db
        try:
            db = get_db(); db.execute("SELECT 1").fetchone(); db.close()
            db_ok = True
        except Exception:
            db_ok = False
        code = 200 if db_ok else 503
        return jsonify({
            "status": "ok" if db_ok else "degraded",
            "system": "KenHut OS", "version": Config.VERSION,
            "database": "connected" if db_ok else "error",
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }), code

    app.logger.info(f"KenHut OS initialised — {'production' if Config.is_production() else 'development'}")
    return app


app = create_app()

if __name__ == '__main__':
    from app.database import init_db
    os.makedirs('database', exist_ok=True)
    init_db()
    print(f"\n  KenHut OS v{Config.VERSION} — {Config.LOCATION}")
    print(f"  http://{Config.HOST}:{Config.PORT}\n")
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
