import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import re
import shutil
import subprocess
from threading import Thread

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (ROOT / "packaging/windows/DOWNLOAD_NUOYAN.cmd").read_text(encoding="ascii")


def test_download_release_binding():
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    for key in ("VERSION", "EXPECTED", "SIZE"):
        assert SCRIPT.count(f'set "{key}=') == 1
        assert f'set "{key}=' in workflow
    assert "Get-FileHash -LiteralPath $CombinedZip" in workflow
    assert "$Prompt, $Downloader)" in workflow
    assert r'".\release\DOWNLOAD_NUOYAN.cmd"' in workflow
    assert '--proto "=https" --proto-redir "=https"' in SCRIPT
    assert SCRIPT.index("call :hash") < SCRIPT.index('ren "%PART%"')


@pytest.mark.skipif(not shutil.which("curl"), reason="curl unavailable")
def test_resume_interrupted_transfer(tmp_path):
    data = b"test payload" * 1000
    offsets = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            start = int(self.headers.get("Range", "bytes=0-")[6:-1])
            offsets.append(start)
            self.send_response(206 if start else 200)
            if start:
                self.send_header("Content-Range", f"bytes {start}-{len(data)-1}/{len(data)}")
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:] if start else data[:5432])

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/test.zip"
        flags = SCRIPT.rsplit('"%CURL%" ', 1)[1].split(' -o "', 1)[0].replace("https", "http")
        part = tmp_path / "test.zip.part"
        cmd = ["curl", *flags.replace('"', "").split(), "--noproxy", "*", "-o", str(part), url]
        try:
            assert subprocess.run(cmd, timeout=10).returncode == 18
            subprocess.run(cmd, timeout=10, check=True)
            assert offsets == [0, 5432]
            assert part.read_bytes() == data
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.skipif(os.name != "nt", reason="requires Windows command processor")
def test_windows_verify_and_rename(tmp_path):
    data = b"verified fixture"
    digest = hashlib.sha256(data).hexdigest()
    script = re.sub(r'set "EXPECTED=.*"', f'set "EXPECTED={digest}"', SCRIPT)
    script = re.sub(r'set "SIZE=.*"', f'set "SIZE={len(data)}"', script)
    (tmp_path / "download.cmd").write_text(script, encoding="ascii")
    version = re.search(r'set "VERSION=(.+)"', script)[1]
    final = tmp_path / f"nuoyan-windows-offline-installer-{version}.zip"
    part = final.with_suffix(".zip.part")

    def run():
        return subprocess.run(
            ["cmd.exe", "/d", "/c", "download.cmd"], cwd=tmp_path, timeout=20,
            env={**os.environ, "NUOYAN_NONINTERACTIVE": "1"},
        ).returncode

    part.write_bytes(b"x" * len(data))
    assert run() != 0 and not final.exists()
    part.write_bytes(data)
    assert run() == 0 and final.read_bytes() == data
    assert run() == 0
    final.write_bytes(b"existing invalid file")
    assert run() != 0 and final.read_bytes() == b"existing invalid file"
