"""
Shows what happens when a message can't be delivered.

What it does: starts a small server that always says "500", which means "something broke here". It sends
that server one message for each of the three systems, and then explains what each system does next.

Why it exists: this is the main point of the whole project. The same failure ends three different ways:
  Remote  counts it as delivered. The message is gone unless you go looking for it.
  Ashby   can switch the connection off, so nothing more arrives until a person turns it back on.
  HiBob   keeps trying for three days, and emails someone to say so.
Code written for one of these will be wrong for the other two.

What's real and what isn't: the server, the messages and the 500 are real, and marked OBSERVED. If you've
set a login for Remote, it also makes one real request there. What each system does afterwards comes from its
public docs (see RESEARCH.md), and is marked DOCUMENTED. We can't make that part happen without a real
company's account.

What it connects to: platforms/remote_client.py, for the one real request.

To run it, from the project folder:
  python -m receiver.failure_demo
"""

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from receiver.config import load_config
from receiver.platforms.remote_client import RemoteClient, RemoteAPIError


class _AlwaysFiveHundred(BaseHTTPRequestHandler):
    """A server that's always broken, on purpose."""

    def log_message(self, fmt, *args):
        """Stays quiet, so the demo's own words are easy to read."""
        pass

    def do_POST(self):
        """Reads the message, then says 500."""
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        body = b'{"error": "simulated downstream failure"}'
        self.send_response(500)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _start_flaky_receiver():
    """
    Starts the broken server on this computer. Port 0 means "pick any free one". It runs in a "thread", which
    lets it work in the background while the rest of the script carries on.
    """
    server = HTTPServer(("127.0.0.1", 0), _AlwaysFiveHundred)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def _deliver_and_observe(url: str, label: str, sample_payload: dict) -> None:
    """Sends one real message to the broken server and prints what came back."""
    body = json.dumps(sample_payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(req, timeout=5)
        print(f"    OBSERVED — unexpected 2xx from the flaky receiver (shouldn't happen).")
    except urllib.error.HTTPError as e:
        print(f"    OBSERVED — {label} delivery attempt hit the flaky local receiver "
              f"and got back HTTP {e.code}. This part is real: an actual request "
              f"was sent and an actual 500 came back.")


def _section(title: str):
    """Prints a title with lines round it."""
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


def run():
    """Runs the demo: one part for each system, then a table to compare them."""
    config = load_config()
    server, flaky_url = _start_flaky_receiver()
    print(f"Local flaky receiver up at {flaky_url} — every request gets a real HTTP 500.")

    try:
        _section("REMOTE")
        _deliver_and_observe(flaky_url, "Remote", {"id": "evt_demo", "type": "employment.created"})

        # Only if you've set a login for Remote.
        if config.remote_client_id and config.remote_client_secret:
            print("    Credentials present — attempting a live sandbox call ...")
            try:
                client = RemoteClient(config)
                events = client.list_webhook_events()
                print(f"    OBSERVED (live sandbox) — list_webhook_events returned "
                      f"{len(events.get('data', []))} record(s). This confirms the API "
                      f"is reachable and authenticated; it does not by itself prove a "
                      f"failed delivery, because that requires a subscribed webhook and "
                      f"a real triggering event in this sandbox company, which this demo "
                      f"does not provision.")
            except RemoteAPIError as e:
                print(f"    Live sandbox call failed: {e}")
        else:
            print("    REMOTE_CLIENT_ID / REMOTE_CLIENT_SECRET not set — skipping the live "
                  "sandbox call. Set them in .env to see this section make a real request.")

        print()
        print("    DOCUMENTED (developer.remote.com/docs/verifying-webhooks, "
              "developer.remote.com/docs/working-with-webhooks):")
        print("    A response of 4xx or 5xx is recorded as a delivered attempt, same as a")
        print("    2xx. There is no automatic retry and no automatic alert. The event is")
        print("    findable afterward only via list_webhook_events, and recoverable only")
        print("    via the replay endpoint — both of which require knowing to look.")
        print("    Silent loss is the failure mode: nothing breaks loudly, nothing pages")
        print("    anyone, the event is just gone unless someone goes looking for it.")

        _section("ASHBY")
        _deliver_and_observe(flaky_url, "Ashby", {"action": "candidateHire", "data": {}})

        print()
        print("    DOCUMENTED (developers.ashbyhq.com/docs/authenticating-webhooks, "
              "developers.ashbyhq.com/docs/retries):")
        print("    Ashby retries with exponential backoff (starting at 10s, up to 10")
        print("    attempts) — EXCEPT for a specific set of status codes, 401/403/404/")
        print("    405/410, which are not retried at all. And if the endpoint is")
        print("    unreachable or returns >= 400 on the very first delivery (including")
        print("    the initial ping sent when the webhook is created), Ashby disables the")
        print("    webhook subscription outright. Not this one event — every future event")
        print("    on this webhook, until a human re-enables it by hand in Admin >")
        print("    Integrations > Webhooks. A transient 500 during a deploy can end an")
        print("    integration's entire event stream with no further attempts and no")
        print("    further warning.")

        _section("HIBOB")
        _deliver_and_observe(flaky_url, "HiBob", {"type": "employee.hired", "payload": {}})

        print()
        print("    DOCUMENTED (apidocs.hibob.com/reference/getting-started-webhooks, "
              "apidocs.hibob.com/docs/migrate-to-webhooks-v2):")
        print("    HiBob retries with exponential backoff for up to 3 days. Bob Admins")
        print("    (and anyone else configured to receive delivery-issue notifications)")
        print("    get an email when delivery starts failing, so a human finds out fast —")
        print("    unlike Remote. If there is no successful delivery across 3 consecutive")
        print("    days, the webhook is deactivated. The brief that shaped this project")
        print("    also names a related, separate failure mode worth stating plainly: on")
        print("    the AUTH side (not delivery — a receiver holding a bad/expired")
        print("    credential and calling HiBob's API), HiBob's WAF blocks the source IP")
        print("    for five minutes after roughly 50 401/403 responses arrive from it")
        print("    within a ten-second window. That specific number is asserted, not")
        print("    verified against HiBob's public docs (see RESEARCH.md) — but a retry")
        print("    loop on an auth error will find it either way, and the block hits")
        print("    every automation sharing that source IP, not just the one that caused")
        print("    it. This is why hibob_client.py never retries a 401/403 (see")
        print("    receiver/platforms/hibob_client.py).")

        _section("SUMMARY")
        print("    Same failure. Three different outcomes:")
        print()
        print(f"    {'Platform':<10}{'On 4xx/5xx':<45}{'Recovery'}")
        print(f"    {'-'*10}{'-'*45}{'-'*20}")
        print(f"    {'Remote':<10}{'Delivered anyway; event silently lost':<45}{'Replay endpoint, if you look'}")
        print(f"    {'Ashby':<10}{'Webhook disabled after one failure':<45}{'Manual re-enable in admin UI'}")
        print(f"    {'HiBob':<10}{'Retried up to 3 days; admins emailed':<45}{'Automatic, until deactivation'}")
        print()
        print("    A receiver written against any one of these models and pointed at the")
        print("    other two is silently wrong for both of them.")

    finally:
        server.shutdown()


if __name__ == "__main__":
    run()
