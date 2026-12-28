"""
The front door for messages from three HR systems.

What it does: a "webhook" is a message one system sends another when something
happens, such as "this person was hired". This runs a small web server that takes
those messages, checks they're real, and puts them in a queue to be dealt with.

Why it's built this way: check first, then say "got it" straight away, and only then
do the slow work. If we took too long to reply, the sender might count it as a
failure. Each of the three systems reacts to a failure in its own unhelpful way. See
RESEARCH.md.

It listens at three addresses:
  POST /webhooks/remote
  POST /webhooks/ashby
  POST /webhooks/hibob

What it connects to: config.py (settings), signatures.py (is it real?), queue.py (the
waiting list), db.py (storage), and the helpers in simulators/ that pick the useful
parts out of a message.

To run it, from the project folder:
  python -m receiver.app

If a system's secret isn't set, its messages are turned away, because we couldn't tell a
real one from a fake. The other systems carry on as normal.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from receiver import db, queue, signatures
from receiver.config import load_config
from receiver.simulators import ashby_payloads, hibob_payloads


class WebhookHandler(BaseHTTPRequestHandler):
    """Deals with one incoming message. Python makes a new one of these each time."""

    config = None  # set by serve() before the server starts

    def log_message(self, fmt, *args):
        """Stays quiet. Python normally prints a line per request, and we print our own."""
        pass

    def do_POST(self):
        """Looks at the address and passes the message to the right helper."""
        if self.path == "/webhooks/remote":
            self._handle_remote()
        elif self.path == "/webhooks/ashby":
            self._handle_ashby()
        elif self.path == "/webhooks/hibob":
            self._handle_hibob()
        else:
            self._respond(404, {"error": "unknown route"})

    # ---- Remote ----

    def _handle_remote(self):
        """
        Checks and stores a message from Remote.

        The other two helpers below work the same way. They're kept apart, and not merged into
        one, because each system signs its messages differently.
        """
        raw_body = self._read_body()
        signature = self.headers.get("X-Remote-Signature")
        timestamp = self.headers.get("X-Remote-Timestamp")

        # Is it really from Remote? A missing signature gets 400 (bad request). A wrong one
        # gets 401 (not allowed). If we never set the secret, that's our fault, so it gets 503
        # (not ready). In every case, we stop here.
        try:
            valid = signatures.verify_remote(
                raw_body, timestamp, signature, self.config.remote_webhook_secret
            )
        except signatures.MissingSecretError as e:
            self._refuse_not_set_up("remote", e)
            return
        except signatures.SignatureError as e:
            print(f"[remote] rejected — {e}")
            self._respond(400, {"error": str(e)})
            return

        if not valid:
            print("[remote] rejected — signature mismatch")
            self._respond(401, {"error": "invalid signature"})
            return

        # It's real, so say "got it" now, before the slow work. Remote counts even an error
        # as "delivered" (see RESEARCH.md), so holding on wouldn't earn us a second try.
        self._respond(200, {"received": True})

        # A "ping" is only a test message, so there's nothing to store.
        event = json.loads(raw_body)
        if event.get("type") == "ping":
            print("[remote] ping/validation event received — no-op")
            return

        event_id = event.get("id")
        event_type = event.get("type", "unknown")
        result = queue.enqueue(
            self.config.db_path, event_id, "remote", event_type, raw_body.decode("utf-8")
        )
        print(f"[remote] {event_type} ({event_id}) -> {result}")

    # ---- Ashby ----

    def _handle_ashby(self):
        """Checks and stores a message from Ashby. Same steps as Remote."""
        raw_body = self._read_body()
        sig_header = self.headers.get("Ashby-Signature")

        try:
            valid = signatures.verify_ashby(raw_body, sig_header, self.config.ashby_webhook_secret)
        except signatures.MissingSecretError as e:
            self._refuse_not_set_up("ashby", e)
            return
        except signatures.SignatureError as e:
            print(f"[ashby] rejected — {e}")
            self._respond(400, {"error": str(e)})
            return

        if not valid:
            print("[ashby] rejected — signature mismatch")
            self._respond(401, {"error": "invalid signature"})
            return

        # Say "got it" straight away. It matters most here. If Ashby gets an error, it can
        # switch the whole connection off, and nothing arrives until a person notices and
        # turns it back on.
        self._respond(200, {"received": True})

        event = json.loads(raw_body)
        if event.get("action") == "ping":
            print("[ashby] ping/validation event received — no-op")
            return

        # One hire sends three messages. "fan_out" is what they share, so the queue can tell
        # they belong together (see queue.py).
        event_id = ashby_payloads.extract_event_id(event)
        fan_out_key = ashby_payloads.extract_fan_out_key(event)
        event_type = event.get("action", "unknown")
        result = queue.enqueue(
            self.config.db_path, event_id, "ashby", event_type,
            raw_body.decode("utf-8"), fan_out_key=fan_out_key,
        )
        print(f"[ashby] {event_type} ({event_id}, fan_out={fan_out_key}) -> {result}")

    # ---- HiBob ----

    def _handle_hibob(self):
        """Checks and stores a message from HiBob. Same steps as Remote."""
        raw_body = self._read_body()
        sig_header = self.headers.get("Bob-Signature")

        try:
            valid = signatures.verify_hibob(raw_body, sig_header, self.config.hibob_webhook_secret)
        except signatures.MissingSecretError as e:
            self._refuse_not_set_up("hibob", e)
            return
        except signatures.SignatureError as e:
            print(f"[hibob] rejected — {e}")
            self._respond(400, {"error": str(e)})
            return

        if not valid:
            print("[hibob] rejected — signature mismatch")
            self._respond(401, {"error": "invalid signature"})
            return

        # Say "got it" straight away. HiBob is the most patient of the three and keeps trying
        # for three days, but being quick costs us nothing.
        self._respond(200, {"received": True})

        event = json.loads(raw_body)
        if event.get("type") == "webhook.ping":
            print("[hibob] ping/validation event received — no-op")
            return

        event_id = hibob_payloads.extract_event_id(event)
        event_type = event.get("type", "unknown")
        result = queue.enqueue(
            self.config.db_path, event_id, "hibob", event_type, raw_body.decode("utf-8")
        )
        print(f"[hibob] {event_type} ({event_id}) -> {result}")

    # ---- plumbing ----

    def _refuse_not_set_up(self, platform: str, error: Exception):
        """
        Turns a message away because we haven't set that system's secret.

        The name of the missing setting is printed for us. The sender only hears "not set up",
        because a stranger has no need to know how our settings are arranged.
        """
        print(f"[{platform}] refused — {error}")
        self._respond(503, {"error": "this webhook is not set up yet"})

    def _read_body(self) -> bytes:
        """Reads the message exactly as it arrived. The signature check needs every byte the same."""
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length else b""

    def _respond(self, status: int, body: dict):
        """Sends a short answer back, with a number that says how it went. 200 means fine."""
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def serve():
    """Gets everything ready, then listens until you press Ctrl+C."""
    config = load_config()
    db.init_db(config.db_path)
    WebhookHandler.config = config

    # Say now which systems aren't ready, so nobody finds out from a lost message. Ashby can
    # switch its webhook off after one refusal, so set the secret before connecting it.
    secrets = {
        "REMOTE_WEBHOOK_SECRET": config.remote_webhook_secret,
        "ASHBY_WEBHOOK_SECRET": config.ashby_webhook_secret,
        "HIBOB_WEBHOOK_SECRET": config.hibob_webhook_secret,
    }
    for name, value in secrets.items():
        if not value:
            print(f"Warning: {name} is not set, so messages from that system will be refused.")

    # "Threading" means it can take several messages at once.
    server = ThreadingHTTPServer((config.receiver_host, config.receiver_port), WebhookHandler)
    print(
        f"Receiver listening on {config.receiver_host}:{config.receiver_port} "
        f"(REMOTE_ENV={config.remote_env}, DRY_RUN={config.dry_run})"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
