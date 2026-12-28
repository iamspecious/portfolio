"""
All the settings, in one place.

What it does: reads settings from "environment variables". Those are named values kept
outside the code, set on the computer that runs it. It also reads them from a file named
.env in the project folder, if there is one.

Why it's built this way: passwords must never be written in the code, where anyone who
sees the repo could read them. .env.example, in the project folder, lists every setting.

What it connects to: nearly every other file here asks this one for its settings.

The one to be careful with is REMOTE_ENV. "sandbox" is a practice system. "production"
is a real company's pay records. If you forget to set it, you get the safe one.
"""

import os

# The .env file sits in the project folder, one folder up from this one. We work that out from
# where this file is, so it's found whichever folder you start the program from.
PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(PROJECT_FOLDER, ".env")


class ConfigError(Exception):
    """Raised when a setting is missing or makes no sense."""
    pass


def read_env_file(path=ENV_FILE):
    """
    Reads the .env file and adds its settings to the ones the program can see.

    What tripped us up: the README said to fill in .env, but nothing read it, so everything you
    typed in there was ignored.

    There's a ready-made library for this (python-dotenv). We don't use it, because the file is
    only lines of NAME=value, and this project avoids add-ons.
    """
    # No file is fine. The settings may have been given another way.
    if not os.path.exists(path):
        return

    with open(path, encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()

            # Skip empty lines, notes, and anything that isn't NAME=value.
            if not line or line.startswith("#") or "=" not in line:
                continue

            # Split at the first "=" only, because a secret can have "=" in it too.
            name, value = line.split("=", 1)
            name = name.strip()
            value = value.strip()

            # Some people put quotes round a value. They aren't part of it, so take them off.
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]

            # A blank value means "not filled in", so leave it out. And if your terminal already
            # set this one, the terminal wins. That lets you change a setting for one run.
            if value and name not in os.environ:
                os.environ[name] = value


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
    """Reads the settings fresh, starting with the .env file."""
    read_env_file()
    return Config()
