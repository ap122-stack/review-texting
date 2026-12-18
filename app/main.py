"""Local web app: login, import, queue, history, opt-outs, settings, help, and the Telnyx webhook."""
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import audit, config, db, importer, messaging, parsing, security
from . import settings as settings_mod
from . import worker as worker_mod
from .messaging import MessagingProblem, iso, segment_info

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.filters["when"] = lambda s: (
    datetime.fromisoformat(s).strftime("%b %d, %Y %I:%M %p").replace(" 0", " ") if s else ""
)

LOGIN_WINDOW = 900  # seconds
LOGIN_MAX_FAILS = 5
_failed_logins: dict[str, list[float]] = {}


class NeedLogin(Exception):
    pass


def _csrf(request: Request) -> str:
    token = request.session.get("csrf")
    if not token:
        token = security.new_csrf_token()
        request.session["csrf"] = token
    return token


async def _checked_form(request: Request):
    form = await request.form()
    expected = request.session.get("csrf", "")
    given = str(form.get("csrf_token", ""))
    if not expected or not secrets.compare_digest(given, expected):
        raise HTTPException(status_code=403, detail="Security check failed. Refresh the page and try again.")
    return form


def _current_user(request: Request):
    uid = request.session.get("uid")
    if not uid:
        raise NeedLogin()
    with db.tx() as conn:
        user = conn.execute("SELECT id, username, role, active FROM users WHERE id = ?", (uid,)).fetchone()
    if user is None or not user["active"]:
        request.session.clear()
        raise NeedLogin()
    return user


def _flash(request: Request, text: str) -> None:
    request.session["flash"] = text


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def _admin_only(request: Request, user):
    """Returns a redirect when the user is not an admin, otherwise None."""
    if user["role"] != "admin":
        _flash(request, "Only the admin can do that.")
        return _redirect("/")
    return None


def _new_password_problem(password: str) -> str | None:
    if len(password) < 12:
        return "Password must be at least 12 characters."
    return None


def _render(request: Request, name: str, user=None, **ctx):
    ctx["csrf"] = _csrf(request)
    ctx["flash"] = request.session.pop("flash", None)
    ctx["user"] = user
    if user is not None:
        with db.tx() as conn:
            ctx["cfg"] = settings_mod.load(conn)
    return templates.TemplateResponse(request, name, ctx)


def _login_blocked(ip: str) -> bool:
    now = time.time()
    recent = [t for t in _failed_logins.get(ip, []) if now - t < LOGIN_WINDOW]
    _failed_logins[ip] = recent
    return len(recent) >= LOGIN_MAX_FAILS


def create_app() -> FastAPI:
    config.load_env()
    config.require_secrets()
    db.init_db()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        worker = worker_mod.Worker().start() if config.run_worker() else None
        yield
        if worker:
            worker.stop()

    app = FastAPI(title="Review Texting", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(
        SessionMiddleware,
        secret_key=config.app_secret(),
        session_cookie="rt_session",
        same_site="lax",
        https_only=config.https_only(),
        max_age=8 * 60 * 60,
    )
    app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")

    @app.exception_handler(NeedLogin)
    async def _need_login(request: Request, exc: NeedLogin):
        with db.tx() as conn:
            has_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0
        return _redirect("/login" if has_users else "/setup")

    # ---------- account ----------
    @app.get("/setup")
    async def setup_form(request: Request):
        with db.tx() as conn:
            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                return _redirect("/login")
        return _render(request, "setup.html")

    @app.post("/setup")
    async def setup_submit(request: Request):
        form = await _checked_form(request)
        username = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))
        if not (3 <= len(username) <= 40):
            _flash(request, "Username must be 3 to 40 characters.")
            return _redirect("/setup")
        if len(password) < 12:
            _flash(request, "Password must be at least 12 characters.")
            return _redirect("/setup")
        if password != str(form.get("password2", "")):
            _flash(request, "The two passwords do not match.")
            return _redirect("/setup")
        with db.tx() as conn:
            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                return _redirect("/login")
            cur = conn.execute(
                "INSERT INTO users(username, password_hash, role, active, created_at) VALUES (?, ?, 'admin', 1, ?)",
                (username, security.hash_password(password), iso(datetime.now())),
            )
            audit.record(conn, username, "admin_created")
        request.session["uid"] = cur.lastrowid
        return _redirect("/")

    @app.get("/login")
    async def login_form(request: Request):
        return _render(request, "login.html")

    @app.post("/login")
    async def login_submit(request: Request):
        form = await _checked_form(request)
        ip = request.client.host if request.client else "unknown"
        if _login_blocked(ip):
            _flash(request, "Too many tries. Wait 15 minutes and try again.")
            return _redirect("/login")
        username = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))
        with db.tx() as conn:
            row = conn.execute("SELECT id, password_hash, active FROM users WHERE username = ?", (username,)).fetchone()
            ok = (row is not None and bool(row["active"])
                  and security.verify_password(password, row["password_hash"]))
            if ok:
                audit.record(conn, username, "login")
        if not ok:
            _failed_logins.setdefault(ip, []).append(time.time())
            _flash(request, "That username or password is not right.")
            return _redirect("/login")
        _failed_logins.pop(ip, None)
        request.session["uid"] = row["id"]
        return _redirect("/")

    @app.post("/logout")
    async def logout(request: Request):
        await _checked_form(request)
        request.session.clear()
        return _redirect("/login")

    # ---------- home ----------
    @app.get("/")
    async def home(request: Request):
        user = _current_user(request)
        with db.tx() as conn:
            cfg = settings_mod.load(conn)
            counts = messaging.dashboard_counts(conn, cfg.now())
        return _render(request, "home.html", user, counts=counts)

    @app.post("/pause")
    async def toggle_pause(request: Request):
        user = _current_user(request)
        await _checked_form(request)
        with db.tx() as conn:
            cfg = settings_mod.load(conn)
            new = "0" if cfg.paused else "1"
            settings_mod.save(conn, {"paused": new})
            audit.record(conn, user["username"], "texting_resumed" if new == "0" else "texting_paused")
        _flash(request, "Texting resumed." if new == "0" else "All texting is paused. Nothing will be sent.")
        return _redirect("/")

    # ---------- import ----------
    @app.get("/import")
    async def import_page(request: Request):
        user = _current_user(request)
        return _render(request, "import.html", user)

    @app.post("/import/upload")
    async def import_upload(request: Request):
        user = _current_user(request)
        form = await _checked_form(request)
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            _flash(request, "Choose a CSV file first.")
            return _redirect("/import")
        data = await upload.read(importer.MAX_BYTES + 1)
        try:
            with db.tx() as conn:
                cfg = settings_mod.load(conn)
                token = importer.create_preview(conn, data, cfg.now())
                counts = importer.preview(conn, token, cfg, cfg.now())
                audit.record(conn, user["username"], "import_previewed", f"{counts['rows']} rows found")
        except importer.ImportProblem as exc:
            _flash(request, str(exc))
            return _redirect("/import")
        return _redirect(f"/import/preview/{token}")

    @app.get("/import/preview/{token}")
    async def import_preview(request: Request, token: str):
        user = _current_user(request)
        try:
            with db.tx() as conn:
                cfg = settings_mod.load(conn)
                counts = importer.preview(conn, token, cfg, cfg.now())
        except importer.ImportProblem as exc:
            _flash(request, str(exc))
            return _redirect("/import")
        return _render(request, "import_preview.html", user, token=token, counts=counts,
                       labels=importer.COUNT_LABELS, keys=importer.COUNT_KEYS)

    @app.post("/import/preview/{token}/confirm")
    async def import_confirm(request: Request, token: str):
        user = _current_user(request)
        await _checked_form(request)
        try:
            with db.tx() as conn:
                cfg = settings_mod.load(conn)
                counts = importer.confirm(conn, token, cfg, cfg.now(), user["username"])
                audit.record(conn, user["username"], "import_confirmed",
                             f"{counts['valid']} texts queued of {counts['rows']} rows")
        except importer.ImportProblem as exc:
            _flash(request, str(exc))
            return _redirect("/import")
        _flash(request, f"Queued {counts['valid']} texts. They will go out during sending hours.")
        return _redirect("/queue")

    @app.post("/import/preview/{token}/cancel")
    async def import_cancel(request: Request, token: str):
        user = _current_user(request)
        await _checked_form(request)
        with db.tx() as conn:
            importer.discard(conn, token)
            audit.record(conn, user["username"], "import_cancelled")
        _flash(request, "Import cancelled. Nothing was saved.")
        return _redirect("/import")

    # ---------- queue ----------
    @app.get("/queue")
    async def queue_page(request: Request):
        user = _current_user(request)
        with db.tx() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE status = 'queued' AND kind != 'test' ORDER BY send_at, id LIMIT 500"
            ).fetchall()
        return _render(request, "queue.html", user, rows=rows)

    @app.post("/queue/{message_id}/cancel")
    async def queue_cancel(request: Request, message_id: int):
        user = _current_user(request)
        await _checked_form(request)
        with db.tx() as conn:
            ok = messaging.cancel_queued(conn, message_id)
            if ok:
                audit.record(conn, user["username"], "text_cancelled", f"message {message_id}")
        _flash(request, "Text cancelled." if ok else "That text was already sent or cancelled.")
        return _redirect("/queue")

    @app.post("/queue/run")
    async def queue_run(request: Request):
        user = _current_user(request)
        await _checked_form(request)
        done = messaging.process_due()
        with db.tx() as conn:
            audit.record(conn, user["username"], "queue_run_now", f"{done} processed")
        _flash(request, f"Checked the queue. {done} text(s) processed. Texts only go out during sending hours.")
        return _redirect("/queue")

    # ---------- history ----------
    @app.get("/history")
    async def history(request: Request):
        user = _current_user(request)
        with db.tx() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE status != 'queued' ORDER BY id DESC LIMIT 300"
            ).fetchall()
        return _render(request, "history.html", user, rows=rows)

    @app.post("/history/{message_id}/retry")
    async def history_retry(request: Request, message_id: int):
        user = _current_user(request)
        await _checked_form(request)
        with db.tx() as conn:
            ok = messaging.retry_failed(conn, message_id, datetime.now().replace(microsecond=0))
            if ok:
                audit.record(conn, user["username"], "retry_failed_text", f"message {message_id}")
        _flash(request, "The failed text was put back in the queue." if ok else "Only failed texts can be retried.")
        return _redirect("/history")

    # ---------- opt-outs ----------
    @app.get("/optouts")
    async def optouts_page(request: Request):
        user = _current_user(request)
        with db.tx() as conn:
            rows = conn.execute("SELECT * FROM optouts ORDER BY id DESC").fetchall()
        return _render(request, "optouts.html", user, rows=rows)

    @app.post("/optouts/add")
    async def optouts_add(request: Request):
        user = _current_user(request)
        form = await _checked_form(request)
        e164 = parsing.normalize_us_phone(str(form.get("phone", "")))
        if not e164:
            _flash(request, "That phone number does not look right.")
            return _redirect("/optouts")
        with db.tx() as conn:
            cfg = settings_mod.load(conn)
            messaging.add_optout(conn, e164, "staff", cfg.now())
            audit.record(conn, user["username"], "optout_added_manually")
        _flash(request, "Added to the opt-out list. No texts will be sent to this number.")
        return _redirect("/optouts")

    @app.post("/optouts/{optout_id}/remove")
    async def optouts_remove(request: Request, optout_id: int):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        form = await _checked_form(request)
        if str(form.get("confirm", "")) != "yes":
            _flash(request, "Not removed. Tick the box to confirm you have written consent from this patient.")
            return _redirect("/optouts")
        with db.tx() as conn:
            conn.execute("DELETE FROM optouts WHERE id = ?", (optout_id,))
            audit.record(conn, user["username"], "optout_removed_manually")
        _flash(request, "Removed from the opt-out list. Only do this with the patient's written consent.")
        return _redirect("/optouts")

    # ---------- settings ----------
    @app.get("/settings")
    async def settings_page(request: Request):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        with db.tx() as conn:
            cfg = settings_mod.load(conn)
        key = config.telnyx_api_key()
        status = {
            "key_set": bool(key),
            "key_tail": key[-4:] if len(key) >= 8 else "",
            "number_set": bool(config.telnyx_from_number()),
            "webhook_on": bool(config.webhook_token()),
        }
        chars, segments = segment_info(cfg.message_template)
        rchars, rsegments = segment_info(cfg.reminder_template)
        return _render(request, "settings.html", user, status=status,
                       chars=chars, segments=segments, rchars=rchars, rsegments=rsegments)

    @app.post("/settings")
    async def settings_save(request: Request):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        form = await _checked_form(request)
        values, errors = settings_mod.validate_form(form)
        if errors:
            _flash(request, " ".join(errors))
            return _redirect("/settings")
        with db.tx() as conn:
            before = settings_mod.raw_values(conn)
            settings_mod.save(conn, values)
            changed = [k for k, v in values.items() if before.get(k) != v]
            audit.record(conn, user["username"], "settings_changed", ", ".join(changed) or "no changes")
        _flash(request, "Settings saved.")
        return _redirect("/settings")

    @app.post("/settings/live")
    async def settings_live(request: Request):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        form = await _checked_form(request)
        turn_on = str(form.get("live", "")) == "on"
        if turn_on:
            if not (config.telnyx_api_key() and config.telnyx_from_number()):
                _flash(request, "Live mode needs the Telnyx key and number in .env first. Still in demo mode.")
                return _redirect("/settings")
            if str(form.get("confirm", "")) != "yes":
                _flash(request, "Live mode is OFF. Tick the box to confirm real texts will be sent.")
                return _redirect("/settings")
        with db.tx() as conn:
            settings_mod.save(conn, {"live_mode": "1" if turn_on else "0"})
            audit.record(conn, user["username"], "live_mode_on" if turn_on else "live_mode_off")
        _flash(request, "LIVE mode is ON. Real texts will be sent." if turn_on else "Demo mode is ON. Nothing is sent.")
        return _redirect("/settings")

    @app.post("/settings/test-text")
    async def settings_test_text(request: Request):
        user = _current_user(request)
        form = await _checked_form(request)
        now = datetime.now().replace(microsecond=0)
        try:
            with db.tx() as conn:
                cfg = settings_mod.load(conn)
                mode = messaging.send_test_text(conn, cfg, str(form.get("phone", "")), now)
                audit.record(conn, user["username"], "test_text", mode)
        except MessagingProblem as exc:
            _flash(request, str(exc))
            return _redirect("/settings")
        if mode == "live":
            _flash(request, "Test text sent to the number you entered.")
        else:
            _flash(request, "DEMO: test text simulated. Nothing was sent.")
        return _redirect("/settings")

    # ---------- users (admin) ----------
    @app.get("/users")
    async def users_page(request: Request):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        with db.tx() as conn:
            rows = conn.execute("SELECT id, username, role, active, created_at FROM users ORDER BY id").fetchall()
        return _render(request, "users.html", user, rows=rows)

    @app.post("/users/add")
    async def users_add(request: Request):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        form = await _checked_form(request)
        username = str(form.get("username", "")).strip()
        password = str(form.get("password", ""))
        role = "admin" if str(form.get("role", "")) == "admin" else "staff"
        if not (3 <= len(username) <= 40):
            _flash(request, "Username must be 3 to 40 characters.")
            return _redirect("/users")
        if problem := _new_password_problem(password):
            _flash(request, problem)
            return _redirect("/users")
        with db.tx() as conn:
            if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                _flash(request, "That username is already taken.")
                return _redirect("/users")
            conn.execute(
                "INSERT INTO users(username, password_hash, role, active, created_at) VALUES (?, ?, ?, 1, ?)",
                (username, security.hash_password(password), role, iso(datetime.now())),
            )
            audit.record(conn, user["username"], "user_added", f"{role} account created")
        _flash(request, f"Added {username} as {role}. Give them the password in person.")
        return _redirect("/users")

    @app.post("/users/{user_id}/reset-password")
    async def users_reset_password(request: Request, user_id: int):
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        form = await _checked_form(request)
        password = str(form.get("password", ""))
        if problem := _new_password_problem(password):
            _flash(request, problem)
            return _redirect("/users")
        with db.tx() as conn:
            cur = conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                               (security.hash_password(password), user_id))
            if cur.rowcount:
                audit.record(conn, user["username"], "password_reset", f"user {user_id}")
        _flash(request, "Password changed." if cur.rowcount else "No such user.")
        return _redirect("/users")

    @app.post("/users/{user_id}/update")
    async def users_update(request: Request, user_id: int):
        """Change role or turn an account on/off. Blocks removing your own admin rights or the last admin."""
        user = _current_user(request)
        if (denied := _admin_only(request, user)) is not None:
            return denied
        form = await _checked_form(request)
        new_role = "admin" if str(form.get("role", "")) == "admin" else "staff"
        active = str(form.get("active", "")) == "1"
        with db.tx() as conn:
            target = conn.execute("SELECT id, username, role, active FROM users WHERE id = ?", (user_id,)).fetchone()
            if target is None:
                _flash(request, "No such user.")
                return _redirect("/users")
            losing_admin = target["role"] == "admin" and (new_role != "admin" or not active)
            if user_id == user["id"] and (losing_admin or not active):
                _flash(request, "You cannot turn off your own admin access or account.")
                return _redirect("/users")
            if losing_admin:
                others = conn.execute(
                    "SELECT COUNT(*) FROM users WHERE role = 'admin' AND active = 1 AND id != ?", (user_id,)
                ).fetchone()[0]
                if others == 0:
                    _flash(request, "At least one active admin must remain.")
                    return _redirect("/users")
            conn.execute("UPDATE users SET role = ?, active = ? WHERE id = ?",
                         (new_role, 1 if active else 0, user_id))
            audit.record(conn, user["username"], "user_updated",
                         f"user {user_id}: role={new_role}, active={int(active)}")
        _flash(request, f"Saved changes for {target['username']}.")
        return _redirect("/users")

    # ---------- own password ----------
    @app.get("/account")
    async def account_page(request: Request):
        user = _current_user(request)
        return _render(request, "account.html", user)

    @app.post("/account/password")
    async def account_password(request: Request):
        user = _current_user(request)
        form = await _checked_form(request)
        current = str(form.get("current", ""))
        new = str(form.get("password", ""))
        if new != str(form.get("password2", "")):
            _flash(request, "The two new passwords do not match.")
            return _redirect("/account")
        if problem := _new_password_problem(new):
            _flash(request, problem)
            return _redirect("/account")
        with db.tx() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
            if not security.verify_password(current, row["password_hash"]):
                _flash(request, "The current password is not right.")
                return _redirect("/account")
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                         (security.hash_password(new), user["id"]))
            audit.record(conn, user["username"], "own_password_changed")
        _flash(request, "Your password was changed.")
        return _redirect("/account")

    # ---------- help ----------
    @app.get("/help")
    async def help_page(request: Request):
        user = _current_user(request)
        return _render(request, "help.html", user)

    # ---------- Telnyx webhook (only active when WEBHOOK_TOKEN is set) ----------
    @app.post("/webhooks/telnyx/{token}")
    async def telnyx_webhook(request: Request, token: str):
        expected = config.webhook_token()
        if not expected or not secrets.compare_digest(token, expected):
            return PlainTextResponse("Not found", status_code=404)
        try:
            body = await request.json()
        except ValueError:
            return PlainTextResponse("Bad request", status_code=400)
        with db.tx() as conn:
            cfg = settings_mod.load(conn)
            messaging.handle_webhook(conn, body if isinstance(body, dict) else {}, cfg.now())
        return {"ok": True}

    return app
