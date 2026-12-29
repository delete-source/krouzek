"""Server pro e2e testy: skutečný app.py nad prázdnou dočasnou složkou, která po skončení zmizí."""

import os
import re
import signal
import sys
import tempfile
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
SERVER = WEB.parent / "server"
sys.path.insert(0, str(SERVER))
import app  # noqa: E402

app.BaseHTTPRequestHandler.log_message = lambda *_: None  # výpis všech požadavků by zahltil výsledky testů


class HandlerWithCsp(app.BaseHTTPRequestHandler):
    """Posílá stejnou Content-Security-Policy jako nginx, aby testy odhalily, že něco blokuje."""

    csp = re.search(r'Content-Security-Policy "([^"]+)"', (SERVER / "nginx-krouzek.conf").read_text("utf-8"))[1]

    def end_headers(self):
        self.send_header("Content-Security-Policy", self.csp)
        super().end_headers()


app.BaseHTTPRequestHandler = HandlerWithCsp
signal.signal(signal.SIGTERM, lambda *_: sys.exit())
port = int(os.environ["E2E_PORT"])
with tempfile.TemporaryDirectory(prefix="krouzek-e2e-") as data:
    store = app.Store(SERVER / "content.json", Path(data))
    store.set_password(os.environ["E2E_PASSWORD"])
    store.set_class_code(os.environ["E2E_CLASS_CODE"])
    app.build_server("127.0.0.1", port, store, {f"http://127.0.0.1:{port}"}, True, WEB / "dist").serve_forever()
