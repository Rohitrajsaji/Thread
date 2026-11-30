"""Synthetic loopback-only application and integration tests for a pre-provisioned CI image."""
import concurrent.futures
import http.client
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path



# The fixture assigns synthetic tenants out of band. A deployed application requires real identity.
ACCOUNTS = {"fixture-a": "tenant-a", "fixture-b": "tenant-b"}
PAGE = b"""<!doctype html><title>Dispatch 42</title><h1>Dispatch 42</h1>
<p role="status">Loading</p><button disabled>Confirm dispatch</button>
<script>
const status = document.querySelector('[role=status]'), button = document.querySelector('button');
async function refresh() {
  const result = await fetch('/api/dispatch/42');
  if (!result.ok) { status.textContent = 'Unavailable'; button.disabled = true; return; }
  const data = await result.json();
  status.textContent = data.state;
  button.disabled = data.state === 'Confirmed';
}
button.onclick = async () => {
  button.disabled = true;
  const result = await fetch('/api/dispatch/42', {method:'POST'});
  await refresh();
  if (result.status === 409) status.textContent = 'Already confirmed';
};
refresh();
</script>"""


def handler_for(database):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, payload, media="application/json"):
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def dispatch(self, confirm=False):
            tenant = ACCOUNTS.get(self.headers.get("X-Fixture-Actor"))
            if not tenant:
                return self.reply(401, {})
            if self.path != "/api/dispatch/42":
                return self.reply(404, {})
            with closing(sqlite3.connect(database, timeout=5)) as db, db:
                if confirm:
                    db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT state FROM dispatch WHERE id=42 AND tenant=?", (tenant,)).fetchone()
                if not row:
                    return self.reply(404, {})
                if confirm and row[0] == "Confirmed":
                    return self.reply(409, {"state": row[0]})
                if confirm:
                    db.execute("UPDATE dispatch SET state='Confirmed' WHERE id=42")
                    db.execute("INSERT INTO ledger VALUES (42, -1)")
                    db.execute("INSERT INTO audit VALUES (42, 'confirmed')")
                    db.commit()
            self.reply(200, {"state": "Confirmed" if confirm else row[0]})

        def do_GET(self):
            if self.path == "/":
                return self.reply(200, PAGE, "text/html")
            self.dispatch()

        def do_POST(self):
            self.dispatch(confirm=True)

        def log_message(self, *args):
            pass

    return Handler


class WarehouseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.database = Path(tmp.name) / "warehouse.db"
        with closing(sqlite3.connect(self.database)) as db:
            db.executescript("""
                CREATE TABLE dispatch(id INTEGER PRIMARY KEY, tenant TEXT, state TEXT);
                CREATE TABLE ledger(dispatch_id INTEGER UNIQUE, delta INTEGER);
                CREATE TABLE audit(dispatch_id INTEGER UNIQUE, event TEXT);
                INSERT INTO dispatch VALUES (42, 'tenant-a', 'Pending');
            """)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.database))
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_port

    def request(self, actor, method="POST"):
        with closing(http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)) as client:
            client.request(method, "/api/dispatch/42", headers={"X-Fixture-Actor": actor})
            return client.getresponse().status

    def counts(self):
        with closing(sqlite3.connect(self.database)) as db:
            return db.execute("SELECT (SELECT COUNT(*) FROM ledger), (SELECT COUNT(*) FROM audit)").fetchone()

    def test_concurrent_confirmation(self):
        barrier = threading.Barrier(2)
        def confirm():
            barrier.wait(timeout=5)
            return self.request("fixture-a")
        with concurrent.futures.ThreadPoolExecutor(2) as workers:
            futures = [workers.submit(confirm) for _ in range(2)]
            self.assertEqual(sorted(f.result() for f in futures), [200, 409])
        self.assertEqual(self.counts(), (1, 1))

    def test_tenant_scope(self):
        self.assertEqual(self.request("fixture-b", "GET"), 404)
        self.assertEqual(self.request("fixture-b"), 404)
        self.assertEqual(self.request("unknown"), 401)
        self.assertEqual(self.counts(), (0, 0))

    def test_browser_repeat_and_reload(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            chrome = os.environ.get("CHROMIUM_PATH")
            browser = pw.chromium.launch(executable_path=chrome)
            try:
                context = browser.new_context(extra_http_headers={"X-Fixture-Actor":"fixture-a"})
                first, stale = context.new_page(), context.new_page()
                for page in [first, stale]:
                    page.goto(f"http://127.0.0.1:{self.port}/")
                    page.get_by_text("Pending", exact=True).wait_for()
                first.get_by_role("button").click()
                first.get_by_text("Confirmed", exact=True).wait_for()
                stale.get_by_role("button").click()
                stale.get_by_text("Already confirmed", exact=True).wait_for()
                stale.reload()
                stale.get_by_text("Confirmed", exact=True).wait_for()
                self.assertTrue(stale.get_by_role("button").is_disabled())
                self.assertEqual(self.counts(), (1, 1))
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
