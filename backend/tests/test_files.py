import io
import subprocess
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from docx import Document
from pypdf import PdfReader, PdfWriter
from sqlalchemy import text

from app import worker
from app.core.config import get_settings
from app.files import parsing

FILES = "/api/v1/files"
PASSWORD = "correct-horse-battery"


def make_pdf(content: str = "") -> bytes:
    """A minimal one-page PDF built by hand (test data)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({content}) Tj ET".encode() if content else b""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % xref
    return bytes(out)


def make_docx() -> bytes:
    document = Document()
    document.add_paragraph("Asha Verma, developer")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text, table.rows[0].cells[1].text = "Skill", "Python"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def signed_in(make_client, email="asha@example.com"):
    client = make_client()
    response = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client


def send(client, name="notes.txt", data=b"Python and SQL"):
    return client.post(FILES, files={"file": (name, data)})


def run_all():
    while worker.run_once():
        pass


def sql(engine, statement, **params):
    with engine.begin() as connection:
        connection.execute(text(statement), params)


@pytest.mark.parametrize("name,data,expected", [
    ("a.pdf", make_pdf("Hello resume"), "Hello resume"),
    ("a.docx", make_docx(), "Skill | Python"),
    ("a.txt", "Résumé ✓".encode(), "Résumé ✓"),
    ("a.md", b"\xef\xbb\xbf# Title", "# Title"),
])
def test_upload_process_and_read(make_client, name, data, expected):
    client = signed_in(make_client)
    created = send(client, name, data)
    assert created.status_code == 201 and created.json()["status"] == "queued"
    url = f"{FILES}/{created.json()['id']}"
    assert client.get(f"{url}/text").status_code == 409
    run_all()  # runs the real parser in a separate process
    assert client.get(url).json()["status"] == "succeeded"
    assert expected in client.get(f"{url}/text").json()["pages"][0]


@pytest.mark.parametrize("name,data,status", [
    ("a.exe", b"MZ", 415), ("noextension", b"text", 415), ("fake.pdf", b"hello", 415),
    ("fake.docx", b"PK not really", 415), ("bin.txt", b"\x00\x01", 415),
    ("latin.txt", b"\xff\xfe\xfa", 415), ("empty.txt", b"", 400),
])
def test_bad_uploads(make_client, name, data, status):
    assert send(signed_in(make_client), name, data).status_code == status


@pytest.mark.parametrize("size,status", [(1000, 201), (1001, 413), (200_000, 413)])
def test_size_limit(make_client, monkeypatch, size, status):
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 1000)
    assert send(signed_in(make_client), data=b"x" * size).status_code == status


def test_missing_file_duplicate_and_limit(make_client, monkeypatch):
    client = signed_in(make_client)
    assert client.post(FILES).status_code == 422
    assert send(client).status_code == 201
    assert send(client, "other-name.txt").status_code == 409
    monkeypatch.setattr(get_settings(), "max_files_per_user", 1)
    assert send(client, data=b"different").json()["error"]["code"] == "file_limit"


def test_path_in_file_name_is_ignored(make_client):
    created = send(signed_in(make_client), "..\\..\\evil/notes.txt")
    assert created.json()["name"] == "notes.txt"


def test_upload_needs_sign_in_and_csrf(make_client):
    assert send(make_client()).status_code == 401
    client = signed_in(make_client)
    del client.headers["X-CSRF-Token"]
    assert send(client).status_code == 403


def test_other_users_cannot_see_or_change_a_file(make_client):
    asha, ravi = signed_in(make_client), signed_in(make_client, "ravi@example.com")
    url = f"{FILES}/{send(asha).json()['id']}"
    assert ravi.get(FILES).json() == []
    for response in (ravi.get(url), ravi.get(f"{url}/text"), ravi.post(f"{url}/retry"), ravi.delete(url)):
        assert response.status_code == 404
    assert asha.get(url).status_code == 200


def test_unknown_and_malformed_ids(make_client):
    client = signed_in(make_client)
    assert client.get(f"{FILES}/{uuid.uuid4()}").status_code == 404
    assert client.get(f"{FILES}/123").status_code == 422
    assert client.get(FILES, params={"limit": 101}).status_code == 422


def test_scanned_pdf_fails_clearly_and_can_be_retried(make_client):
    client = signed_in(make_client)
    url = f"{FILES}/{send(client, 'scan.pdf', make_pdf()).json()['id']}"
    assert client.post(f"{url}/retry").status_code == 409
    run_all()
    result = client.get(url).json()
    assert result["status"] == "failed" and "No selectable text" in result["error"]
    assert client.post(f"{url}/retry").json()["status"] == "queued"


def test_delete_and_account_deletion_remove_disk_files(make_client):
    client = signed_in(make_client)
    first = send(client).json()["id"]
    send(client, data=b"second")
    stored = lambda: [p for p in get_settings().upload_dir.rglob("*") if p.is_file()]
    assert len(stored()) == 2
    assert client.delete(f"{FILES}/{first}").status_code == 204
    assert len(stored()) == 1
    assert client.get("/api/v1/auth/export").json()["files"][0]["name"] == "notes.txt"
    client.request("DELETE", "/api/v1/auth/me", json={"password": PASSWORD})
    assert stored() == []


def test_unexpected_errors_are_retried_three_times(make_client, monkeypatch):
    client = signed_in(make_client)
    url = f"{FILES}/{send(client).json()['id']}"

    def crash(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr(worker, "run_parser", crash)
    run_all()
    assert client.get(url).json()["status"] == "failed"
    assert "boom" not in client.get(url).text


@pytest.mark.parametrize("attempts,expected", [(1, "succeeded"), (3, "failed")])
def test_interrupted_task_is_recovered(make_client, db_engine, attempts, expected):
    client = signed_in(make_client)
    url = f"{FILES}/{send(client).json()['id']}"
    sql(db_engine, "UPDATE tasks SET status='running', attempts=:a, updated_at=:t",
        a=attempts, t=datetime.now(timezone.utc) - timedelta(minutes=10))
    run_all()
    assert client.get(url).json()["status"] == expected


def test_file_deleted_during_processing(make_client, monkeypatch):
    client = signed_in(make_client)
    url = f"{FILES}/{send(client).json()['id']}"

    def delete_then_return(*args):
        client.delete(url)
        return ["text"]

    monkeypatch.setattr(worker, "run_parser", delete_then_return)
    assert worker.run_once() is True
    assert client.get(url).status_code == 404


def test_password_protected_and_long_pdfs():
    def rebuild(pages=1, password=None):
        writer = PdfWriter()
        for _ in range(pages):
            writer.add_page(PdfReader(io.BytesIO(make_pdf("x"))).pages[0])
        if password:
            writer.encrypt(password, algorithm="RC4-128")
        buffer = io.BytesIO()
        writer.write(buffer)
        return buffer.getvalue()

    with pytest.raises(parsing.ParseError, match="password"):
        parsing.extract(rebuild(password="secret"), "pdf")
    with pytest.raises(parsing.ParseError, match="more than"):
        parsing.extract(rebuild(pages=51), "pdf")
    assert len(parsing.extract(rebuild(pages=50), "pdf")) == 50


def test_damaged_too_long_and_slow_files(monkeypatch, tmp_path):
    with pytest.raises(parsing.ParseError, match="damaged"):
        parsing.extract(b"%PDF-broken", "pdf")
    with pytest.raises(parsing.ParseError, match="too much text"):
        parsing.extract(b"x" * (parsing.MAX_CHARS + 1), "txt")

    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired("parser", 1)

    monkeypatch.setattr(worker.subprocess, "run", slow)
    with pytest.raises(parsing.ParseError, match="too long"):
        worker.run_parser(tmp_path / "x", "txt")
