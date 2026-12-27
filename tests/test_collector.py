"""Tests for the collector, using a small stand-in server on this computer.

These show that the collector saves bytes unchanged and records failures.
They do NOT show that EPA's real services behave this way.
"""

import datetime
import hashlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import collect_epa_records as collector


class StandInServer(BaseHTTPRequestHandler):
    def do_GET(self):
        if "get_dfr" in self.path:
            self.send_response(500)
            body = b"server error"
        elif "get_facilities" in self.path:
            self.send_response(200)
            body = b'{"Results": {"QueryID": "42"}}'
        else:
            self.send_response(200)
            body = b"npdes_id\r\nMADE-UP\r\n"
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def stand_in(tmp_path, monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), StandInServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}/"
    monkeypatch.setattr(collector, "SERVICES", address)
    monkeypatch.setattr(collector, "WEBSITE", address)
    monkeypatch.setattr(collector, "SECONDS_BETWEEN_CALLS", 0)
    monkeypatch.setattr(collector, "OUTPUT_FOLDER", tmp_path / "raw_epa_records")
    yield tmp_path
    server.shutdown()


def test_saves_exact_bytes_and_records_failures(stand_in, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["collector", "ca0005134"])
    assert collector.main() == 0
    folder = stand_in / "raw_epa_records"
    saved = (folder / "CA0005134_effluent.csv").read_bytes()
    assert saved == b"npdes_id\r\nMADE-UP\r\n"
    manifest = json.loads((folder / "manifest.json").read_text())
    by_file = {entry["file"]: entry for entry in manifest}
    assert by_file["CA0005134_effluent.csv"]["sha256"] == hashlib.sha256(saved).hexdigest()
    assert "500" in by_file["CA0005134_facility_report.json"]["error"]
    assert (stand_in / "raw_epa_records.zip").exists()


def test_full_run_asks_for_state_list_and_shortlist(stand_in, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["collector"])
    assert collector.main() == 0
    folder = stand_in / "raw_epa_records"
    manifest = json.loads((folder / "manifest.json").read_text())
    assert len(manifest) == 4 + 2 + 3 * len(collector.SHORTLIST)
    assert any("qid=42" in entry["url"] for entry in manifest)


def test_unreachable_server_is_a_plain_failure(stand_in, monkeypatch):
    monkeypatch.setattr(collector, "SERVICES", "http://127.0.0.1:1/")
    monkeypatch.setattr(collector, "WEBSITE", "http://127.0.0.1:1/")
    monkeypatch.setattr(sys, "argv", ["collector", "CA0005134"])
    assert collector.main() == 1


def test_does_not_overwrite_an_earlier_run(stand_in, monkeypatch):
    (stand_in / "raw_epa_records").mkdir()
    monkeypatch.setattr(sys, "argv", ["collector", "CA0005134"])
    assert collector.main() == 2


def test_rejects_something_that_is_not_a_permit_id(stand_in, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["collector", "../etc"])
    assert collector.main() == 2


def test_date_range_handles_leap_day():
    assert collector.date_range(datetime.date(2028, 2, 29), 3) == ("02/28/2025", "02/29/2028")
