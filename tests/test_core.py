"""Unit tests: phones, CSV import, dedupe, cooldown, consent, opt-outs, sending hours, reminders, demo safety,
templates, retention, and security basics."""
from datetime import date, datetime, time

import pytest

from app import db, importer, messaging, parsing, retention, scheduling, security, settings as S, sms

NOW = datetime(2026, 12, 18, 10, 0, 0)  # a Friday, inside sending hours
FAKE_PHONE = "+15555550101"


def set_settings(**values):
    with db.tx() as conn:
        S.save(conn, {k: str(v) for k, v in values.items()})


def visit(phone=FAKE_PHONE, visit_date=date(2026, 12, 18), visit_time=time(9, 0), first="Alex", phone_hash=None):
    return {"first_name": first, "phone": phone, "visit_date": visit_date, "visit_time": visit_time,
            "consent": True, "dob": None, "age": None,
            "phone_hash": phone_hash or security.phone_hash(phone)}


# ---------- phone normalization ----------
@pytest.mark.parametrize("raw,expected", [
    ("(555) 555-0101", "+15555550101"),
    ("555-555-0101", "+15555550101"),
    ("1-555-555-0101", "+15555550101"),
    ("+1 555 555 0101", "+15555550101"),
    ("555-555-010", None),         # too short
    ("+44 20 7946 0958", None),    # not a US number
    ("055-555-0101", None),        # area code cannot start with 0
    ("", None),
    (None, None),
    ("call me", None),
])
def test_phone_normalization(raw, expected):
    assert parsing.normalize_us_phone(raw) == expected


# ---------- CSV import preview counts ----------
def test_sample_import_preview_counts(sample_csv):
    with db.tx() as conn:
        token = importer.create_preview(conn, sample_csv, NOW)
        counts = importer.preview(conn, token, S.load(conn), NOW)
    assert counts["rows"] == 11
    assert counts["valid"] == 5               # Alex, Jordan, Taylor, Riley (once), Drew
    assert counts["missing_phone"] == 1       # Casey
    assert counts["no_consent"] == 2          # Sam, Jamie
    assert counts["minor"] == 1               # Morgan, 14 years old from date of birth
    assert counts["duplicate"] == 1           # second Riley row, same phone and date
    assert counts["bad_date"] == 1            # 13/45/2026
    assert counts["opted_out"] == 0
    assert counts["recently_texted"] == 0


def test_missing_required_column_is_explained():
    with pytest.raises(importer.ImportProblem, match="texting_consent"):
        importer.parse_rows(b"first_name,mobile_phone,visit_date\nA,555-555-0101,2026-12-10\n")


def test_preview_saves_no_patients_until_confirmed(sample_csv):
    with db.tx() as conn:
        importer.create_preview(conn, sample_csv, NOW)
        assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM pending_imports").fetchone()[0] == 1


def test_confirm_queues_only_valid_rows_and_encrypts_names(sample_csv):
    with db.tx() as conn:
        token = importer.create_preview(conn, sample_csv, NOW)
        importer.confirm(conn, token, S.load(conn), NOW, "tester")
        rows = conn.execute("SELECT * FROM messages WHERE kind = 'initial' AND status = 'queued'").fetchall()
        assert len(rows) == 5
        row = rows[0]
        assert row["phone_enc"] != FAKE_PHONE
        assert security.decrypt(row["phone_enc"]) in {"+15555550101", "+15555550102", "+15555550106",
                                                       "+15555550107", "+15555550108"}
        assert row["phone_last4"] == security.decrypt(row["phone_enc"])[-4:]
        assert conn.execute("SELECT COUNT(*) FROM pending_imports").fetchone()[0] == 0


# ---------- dedupe and cooldown ----------
def test_second_import_of_same_file_is_all_duplicates(sample_csv):
    with db.tx() as conn:
        cfg = S.load(conn)
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), cfg, NOW, "t")
        counts = importer.preview(conn, importer.create_preview(conn, sample_csv, NOW), cfg, NOW)
    assert counts["valid"] == 0
    assert counts["duplicate"] == 6  # the 5 already imported, plus the repeated Riley row


def test_cooldown_blocks_new_visit_within_90_days_and_allows_after():
    first = b"first_name,mobile_phone,visit_date,texting_consent\nAlex,555-555-0101,2026-12-10,yes\n"
    later = b"first_name,mobile_phone,visit_date,texting_consent\nAlex,555-555-0101,2026-12-15,yes\n"
    with db.tx() as conn:
        cfg = S.load(conn)
        importer.confirm(conn, importer.create_preview(conn, first, NOW), cfg, NOW, "t")
        counts = importer.preview(conn, importer.create_preview(conn, later, NOW), cfg, NOW)
        assert counts["recently_texted"] == 1 and counts["valid"] == 0
        much_later = datetime(2027, 4, 1, 10, 0)  # well past 90 days
        counts = importer.preview(conn, importer.create_preview(conn, later, much_later), cfg, much_later)
        assert counts["valid"] == 1


# ---------- consent, minors, opt-outs ----------
def test_no_consent_rows_never_get_a_text(sample_csv):
    with db.tx() as conn:
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), S.load(conn), NOW, "t")
        assert conn.execute("SELECT COUNT(*) FROM text_history").fetchone()[0] == 5


def test_minor_skipped_by_default_and_allowed_when_setting_on():
    row = visit()
    row.update({"dob": date(2012, 3, 14), "visit_date": date(2026, 12, 10)})
    assert importer._is_minor(row, allow_minors=False) is True
    assert importer._is_minor(row, allow_minors=True) is False


def test_stop_reply_blocks_future_imports_and_cancels_queue(sample_csv):
    with db.tx() as conn:
        cfg = S.load(conn)
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), cfg, NOW, "t")
        assert messaging.handle_inbound(conn, "(555) 555-0102", "stop", NOW) == "opted_out"
        left = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE status = 'queued' AND phone_last4 = '0102'").fetchone()[0]
        assert left == 0
        counts = importer.preview(conn, importer.create_preview(conn, sample_csv, NOW), cfg, NOW)
        assert counts["opted_out"] == 1


def test_start_does_not_undo_stop():
    with db.tx() as conn:
        messaging.handle_inbound(conn, "555-555-0102", "STOP", NOW)
        assert messaging.handle_inbound(conn, "555-555-0102", "START", NOW) == "ignored"
        assert messaging.is_opted_out(conn, security.phone_hash("+15555550102"))


def test_optout_blocks_test_text():
    set_settings(review_link="https://g.page/r/fake")
    with db.tx() as conn:
        messaging.add_optout(conn, "+15555550103", "staff", NOW)
        with pytest.raises(messaging.MessagingProblem, match="opted out"):
            messaging.send_test_text(conn, S.load(conn), "555-555-0103", NOW)


# ---------- sending hours and scheduling ----------
def test_next_window_moves_times_into_sending_hours():
    assert scheduling.next_window(datetime(2026, 12, 18, 6, 30), 9, 19) == datetime(2026, 12, 18, 9, 0)
    assert scheduling.next_window(datetime(2026, 12, 18, 20, 0), 9, 19) == datetime(2026, 12, 19, 9, 0)
    assert scheduling.next_window(datetime(2026, 12, 18, 12, 15), 9, 19) == datetime(2026, 12, 18, 12, 15)


def test_queue_sends_only_inside_sending_hours(sample_csv):
    set_settings(review_link="https://g.page/r/fake")
    with db.tx() as conn:
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), S.load(conn), NOW, "t")
    assert messaging.process_due(now=datetime(2026, 12, 18, 7, 0)) == 0      # too early
    assert messaging.process_due(now=datetime(2026, 12, 18, 20, 0)) == 0     # too late
    assert messaging.process_due(now=datetime(2026, 12, 18, 10, 0)) == 5     # inside hours


def test_pause_stops_queue_processing(sample_csv):
    set_settings(review_link="https://g.page/r/fake", paused=1)
    with db.tx() as conn:
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), S.load(conn), NOW, "t")
    assert messaging.process_due(now=NOW) == 0


def test_no_review_link_means_nothing_is_sent(sample_csv):
    with db.tx() as conn:
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), S.load(conn), NOW, "t")
    assert messaging.process_due(now=NOW) == 0


# ---------- reminders ----------
def test_reminder_created_two_days_after_first_text():
    set_settings(review_link="https://g.page/r/fake", reminder_enabled=1, reminder_days=2)
    with db.tx() as conn:
        messaging.queue_initial(conn, visit(), S.load(conn), NOW, None)
        m = conn.execute("SELECT * FROM messages").fetchone()
        messaging.deliver(conn, m, S.load(conn), NOW, sms.MockSender())
        reminder = conn.execute("SELECT * FROM messages WHERE kind = 'reminder'").fetchone()
        assert reminder is not None and reminder["status"] == "queued"
        assert reminder["send_at"] == "2026-12-20T10:00:00"


def test_reminder_waits_for_sending_hours():
    assert scheduling.reminder_send_at(datetime(2026, 12, 18, 19, 30), 2, 9, 19) == datetime(2026, 12, 21, 9, 0)


def test_reminder_can_be_turned_off():
    set_settings(review_link="https://g.page/r/fake", reminder_enabled=0)
    with db.tx() as conn:
        messaging.queue_initial(conn, visit(), S.load(conn), NOW, None)
        m = conn.execute("SELECT * FROM messages").fetchone()
        messaging.deliver(conn, m, S.load(conn), NOW, sms.MockSender())
        assert conn.execute("SELECT COUNT(*) FROM messages WHERE kind = 'reminder'").fetchone()[0] == 0


# ---------- demo and live safety ----------
def test_demo_mode_never_calls_telnyx(monkeypatch, sample_csv):
    def must_not_be_called(*args, **kwargs):
        raise AssertionError("Telnyx must not be called in demo mode")
    monkeypatch.setattr(sms.TelnyxSender, "send", must_not_be_called)
    monkeypatch.setenv("TELNYX_API_KEY", "test-fake-telnyx-value")
    monkeypatch.setenv("TELNYX_FROM_NUMBER", "+15555550199")
    set_settings(review_link="https://g.page/r/fake", live_mode=0)
    with db.tx() as conn:
        importer.confirm(conn, importer.create_preview(conn, sample_csv, NOW), S.load(conn), NOW, "t")
    assert messaging.process_due(now=NOW) == 5
    with db.tx() as conn:
        modes = {r["mode"] for r in conn.execute("SELECT mode FROM messages WHERE status = 'sent'")}
    assert modes == {"demo"}


def test_live_mode_uses_telnyx_only_when_on_and_keys_present(monkeypatch):
    calls = []
    monkeypatch.setattr(sms.TelnyxSender, "send", lambda self, to, body: calls.append(to) or "live-123")
    monkeypatch.setenv("TELNYX_API_KEY", "test-fake-telnyx-value")
    monkeypatch.setenv("TELNYX_FROM_NUMBER", "+15555550199")
    set_settings(review_link="https://g.page/r/fake", live_mode=1)
    with db.tx() as conn:
        messaging.queue_initial(conn, visit(), S.load(conn), NOW, None)  # visit 09:00 + 2h = 11:00
    assert messaging.process_due(now=datetime(2026, 12, 18, 11, 30)) == 1
    assert calls == [FAKE_PHONE]


def test_live_requested_without_keys_stays_demo(monkeypatch):
    monkeypatch.setenv("TELNYX_API_KEY", "")
    monkeypatch.setenv("TELNYX_FROM_NUMBER", "")
    assert isinstance(sms.get_sender(live_requested=True), sms.MockSender)


def fake_aws_env(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER", "aws")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_SMS_FROM", "+15555550199")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-fake-id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-fake-value")


def test_aws_is_live_only_when_fully_set_up(monkeypatch):
    fake_aws_env(monkeypatch)
    assert isinstance(sms.get_sender(live_requested=True), sms.AwsSender)
    assert isinstance(sms.get_sender(live_requested=False), sms.MockSender)
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "")
    assert isinstance(sms.get_sender(live_requested=True), sms.MockSender)


def test_unknown_provider_stays_demo(monkeypatch):
    fake_aws_env(monkeypatch)
    monkeypatch.setenv("SMS_PROVIDER", "typo")
    assert isinstance(sms.get_sender(live_requested=True), sms.MockSender)


def stubbed_aws_sender(monkeypatch):
    """A real boto3 client with AWS's replies faked, so no network is used."""
    from botocore.stub import Stubber

    fake_aws_env(monkeypatch)
    sender = sms.get_sender(live_requested=True)
    client = sender._client()
    monkeypatch.setattr(sender, "_client", lambda: client)
    return sender, Stubber(client)


def test_aws_send_uses_the_expected_request(monkeypatch):
    sender, stub = stubbed_aws_sender(monkeypatch)
    stub.add_response("send_text_message", {"MessageId": "aws-123"}, {
        "DestinationPhoneNumber": FAKE_PHONE, "OriginationIdentity": "+15555550199",
        "MessageBody": "hello", "MessageType": "TRANSACTIONAL"})
    with stub:
        assert sender.send(FAKE_PHONE, "hello") == "aws-123"


def test_aws_errors_never_show_the_phone_number(monkeypatch):
    sender, stub = stubbed_aws_sender(monkeypatch)
    stub.add_client_error("send_text_message", "ConflictException", f"{FAKE_PHONE} is opted out")
    with stub, pytest.raises(sms.SmsError) as err:
        sender.send(FAKE_PHONE, "hello")
    assert "ConflictException" in str(err.value) and FAKE_PHONE not in str(err.value)


# ---------- templates ----------
def test_template_renders_and_counts_characters():
    text = messaging.render(S.DEFAULT_TEMPLATE, "Alex", "Sample Clinic", "https://g.page/r/abc")
    assert "Hi Alex" in text and "Sample Clinic" in text and "https://g.page/r/abc" in text
    assert "{" not in text
    assert messaging.render(S.DEFAULT_TEMPLATE, None, "X", "https://l").startswith("Hi there")
    assert messaging.segment_info("a" * 160) == (160, 1)
    assert messaging.segment_info("a" * 161) == (161, 2)


def test_default_message_contains_no_health_words():
    text = messaging.render(S.DEFAULT_TEMPLATE, "Alex", "Clinic", "https://l").lower()
    for word in ("diagnos", "treatment", "visit reason", "medication", "lab", "prescription"):
        assert word not in text


def test_template_must_have_link_and_stop():
    assert S.template_problems(S.DEFAULT_TEMPLATE) == []
    assert any("review_link" in p for p in S.template_problems("Hi {first_name}. STOP to quit."))
    assert any("STOP" in p for p in S.template_problems("Review: {review_link}"))
    assert any("Unknown placeholder" in p for p in S.template_problems("{diagnosis} {review_link} STOP"))


# ---------- retention ----------
def test_retention_deletes_patient_rows_but_keeps_optouts(sample_csv):
    old = datetime(2026, 9, 1, 10, 0)
    with db.tx() as conn:
        importer.confirm(conn, importer.create_preview(conn, sample_csv, old), S.load(conn), old, "t")
        messaging.add_optout(conn, "+15555550109", "staff", old)
        assert retention.run(conn, S.load(conn), NOW) > 0
        assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM visit_keys").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM optouts").fetchone()[0] == 1
        assert messaging.is_opted_out(conn, security.phone_hash("+15555550109"))


# ---------- security basics ----------
def test_password_hashing_round_trip():
    stored = security.hash_password("a very long passphrase")
    assert security.verify_password("a very long passphrase", stored)
    assert not security.verify_password("wrong", stored)
    assert "a very long passphrase" not in stored


def test_mask_phone_format():
    assert security.mask_phone("1234") == "***-***-1234"


def test_settings_validation_rejects_bad_values():
    _, errors = S.validate_form({
        "practice_name": "Clinic", "review_link": "ftp://nope", "send_delay_hours": "2",
        "reminder_days": "2", "send_start_hour": "19", "send_end_hour": "9", "cooldown_days": "90",
        "retention_days": "30", "timezone": "America/New_York",
        "message_template": S.DEFAULT_TEMPLATE, "reminder_template": S.DEFAULT_REMINDER,
    })
    assert any("https" in e for e in errors)
    assert any("earliest" in e for e in errors)
