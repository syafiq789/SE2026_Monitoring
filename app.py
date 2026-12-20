"""
Sistem Informasi Monitoring Sensus Ekonomi 2026 (SE2026)
BPS Kabupaten Banyuwangi

File ini merupakan Application Factory utama Flask yang bertugas:
1. Menginisialisasi instance Flask dan ekstensi database SQLAlchemy.
2. Mendaftarkan seluruh controller modular (Blueprints) dari folder routes/.
3. Mengatur penanganan sesi, filter template Jinja2, dan middleware Vercel.
"""

import logging
import os

from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import OperationalError

from config import Config, get_external_database_url
from extensions import db


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    key = app.config.get("SECRET_KEY", "")
    if not key or key in {
        "se2026-bps-banyuwangi-secret-key-local", "se2026-bps-banyuwangi-secret",
        "replace-with-a-random-secret",
    }:
        raise RuntimeError("Set SECRET_KEY to a unique random secret before starting the application.")
    if app.config.get("IS_VERCEL") and (
        not get_external_database_url()
        or app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite")
    ):
        raise RuntimeError("Vercel requires DATABASE_URL for a persistent external database.")

    try:
        Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
        Path(app.config["EXPORT_FOLDER"]).mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    db.init_app(app)

    from routes.api_routes import api_bp
    from routes.auth_routes import auth_bp
    from routes.dashboard_routes import dashboard_bp
    from routes.export_routes import export_bp
    from routes.followup_routes import followup_bp
    from routes.gis_routes import gis_bp
    from routes.log_routes import log_bp
    from routes.monitoring_routes import monitoring_bp
    from routes.upload_routes import upload_bp
    from routes.user_routes import user_bp

    for blueprint in (
        auth_bp,
        dashboard_bp,
        monitoring_bp,
        gis_bp,
        followup_bp,
        upload_bp,
        export_bp,
        user_bp,
        log_bp,
        api_bp,
    ):
        app.register_blueprint(blueprint)

    _schema_initialized = False

    @app.before_request
    def _ensure_cloud_schema():
        nonlocal _schema_initialized
        if _schema_initialized or not app.config.get("IS_VERCEL") or app.config.get("TESTING"):
            return
        try:
            import models  # noqa: F401
            from models.user import User

            db.create_all()
            bootstrap_password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD", "").strip()
            if bootstrap_password:
                bootstrap_username = os.getenv("ADMIN_BOOTSTRAP_USERNAME", "admin").strip() or "admin"
                bootstrap_email = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "admin@se2026.bps.go.id").strip() or "admin@se2026.bps.go.id"
                admin_user = User.query.filter_by(username=bootstrap_username).first()
                if admin_user is None:
                    admin_user = User(
                        nama_lengkap="Administrator SE2026",
                        username=bootstrap_username,
                        email=bootstrap_email,
                        role="admin",
                        is_active=True,
                    )
                    admin_user.set_password(bootstrap_password)
                    db.session.add(admin_user)
                    db.session.commit()
                elif not admin_user.check_password(bootstrap_password) or admin_user.role != "admin" or not admin_user.is_active:
                    admin_user.role = "admin"
                    admin_user.is_active = True
                    admin_user.set_password(bootstrap_password)
                    db.session.commit()
            _schema_initialized = True
        except Exception as exc:
            db.session.rollback()
            app.logger.warning("Inisialisasi skema cloud dilewati: %s", exc)

    @app.route("/")
    def index():
        from utils.decorators import _current_user

        user = _current_user()
        if user and user.is_active:
            return redirect(url_for("dashboard.dashboard"))
        session.clear()
        return redirect(url_for("auth.login"))

    @app.context_processor
    def inject_globals():
        from utils.decorators import _current_user

        return {"current_user": _current_user()}

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def too_large(_error):
        flash("Ukuran file melebihi batas maksimum 32 MB.", "danger")
        return redirect(request.referrer or url_for("dashboard.dashboard"))

    @app.errorhandler(OperationalError)
    def database_unavailable(error):
        db.session.rollback()
        app.logger.exception("Database tidak tersedia: %s", error)
        return render_template(
            "500.html",
            friendly_message="Tidak dapat terhubung ke database. Pastikan layanan database aktif dan konfigurasi koneksi sudah benar.",
        ), 500

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        app.logger.exception("Kesalahan aplikasi: %s", error)
        return render_template("500.html", friendly_message=None), 500

    try:
        log_dir = Path("/tmp") if os.getenv("VERCEL") else Path(app.root_path)
        log_file = log_dir / "se2026.log"
        handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s: %(message)s"))
        handler.setLevel(logging.INFO)
        if not any(isinstance(item, RotatingFileHandler) for item in app.logger.handlers):
            app.logger.addHandler(handler)
    except OSError:
        pass

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config.get("DEBUG", False))
