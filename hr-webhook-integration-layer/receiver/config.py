"""
All the settings, in one place.

What it does: reads settings from "environment variables". Those are named values kept
outside the code, set on the computer that runs it.

Why it's built this way: passwords must never be written in the code, where anyone who
sees the repo could read them. .env.example, in the project folder, lists every setting.

What it connects to: nearly every other file here asks this one for its settings.

The one to be careful with is REMOTE_ENV. "sandbox" is a practice system. "production"
is a real company's pay records. If you forget to set it, you get the safe one.
"""

import os


class ConfigError(Exception):
    """Raised when a setting is missing or makes no sense."""
    pass


def _env(name, default=None, required=False):
    """Reads one setting. It can fall back to a default, or insist that there is one."""
    val = os.environ.get(name, default)
    if required and not val:
        raise ConfigError(f"Required environment variable {name} is not set.")
    return val


class Config:
    """Holds every setting, ready to use."""

    # "__init__" runs once, when the program asks for its settings. It reads and checks them all.
    def __init__(self):
        # ---- Remote: the one we really connect to ----
        # Anything other than the two known words stops the program. A typo shouldn't be able
        # to pick the wrong system.
        self.remote_env = _env("REMOTE_ENV", "sandbox")
        if self.remote_env not in ("sandbox", "production"):
            raise ConfigError(
                f"REMOTE_ENV must be 'sandbox' or 'production', got {self.remote_env!r}."
            )
        self.remote_base_url = (
            "https://gateway.remote-sandbox.com"
            if self.remote_env == "sandbox"
            else "https://gateway.remote.com"
        )
        self.remote_client_id = _env("REMOTE_CLIENT_ID")
        self.remote_client_secret = _env("REMOTE_CLIENT_SECRET")
        self.remote_webhook_secret = _env("REMOTE_WEBHOOK_SECRET")

        # ---- Ashby: practice messages only (see RESEARCH.md) ----
        self.ashby_api_key = _env("ASHBY_API_KEY")
        self.ashby_webhook_secret = _env("ASHBY_WEBHOOK_SECRET")

        # ---- HiBob: practice messages only (see RESEARCH.md) ----
        self.hibob_service_user_id = _env("HIBOB_SERVICE_USER_ID")
        self.hibob_service_user_token = _env("HIBOB_SERVICE_USER_TOKEN")
        self.hibob_webhook_secret = _env("HIBOB_WEBHOOK_SECRET")

        # ---- Our own server ----
        self.receiver_host = _env("RECEIVER_HOST", "0.0.0.0")
        self.receiver_port = int(_env("RECEIVER_PORT", "8787"))
        self.db_path = _env("DB_PATH", "hr_integration.sqlite3")

        # ---- Dry run ----
        # A dry run does everything except the last step, so nothing is really sent. It's on
        # unless this is set to "false", in capitals or not. Anything else keeps it on.
        self.dry_run = _env("DRY_RUN", "true").strip().lower() != "false"

    def require_remote_credentials(self):
        """Stops with a clear message if the Remote login isn't set."""
        if not (self.remote_client_id and self.remote_client_secret):
            raise ConfigError(
                "REMOTE_CLIENT_ID / REMOTE_CLIENT_SECRET are not set — "
                "no live Remote sandbox call is possible without them."
            )

    def is_production(self):
        """Are we pointed at the real system? Nothing calls this yet."""
        return self.remote_env == "production"


def load_config():
    """Reads the settings fresh."""
    return Config()
