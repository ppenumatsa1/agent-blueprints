"""Single-replica container entry point with explicitly ephemeral server-side sessions."""

import os
import secrets
import subprocess
import sys
import tempfile


def main() -> None:
    if os.environ.get("KNOWLEDGE_EPHEMERAL_SESSIONS") == "1":
        directory = tempfile.mkdtemp(prefix="knowledge-sessions-")
        os.chmod(directory, 0o700)
        os.environ["KNOWLEDGE_DATA_DIR"] = directory
        os.environ["KNOWLEDGE_SESSION_SECRET"] = secrets.token_urlsafe(64)
    os.environ["DJANGO_SETTINGS_MODULE"] = "knowledge_agent.web.settings"
    subprocess.run(  # noqa: S603 - fixed executable and Django command, no caller input.
        [sys.executable, "-m", "django", "migrate", "--noinput", "--verbosity", "0"],
        check=True,
    )
    os.execv(  # noqa: S606 - fixed executable and Gunicorn arguments.
        sys.executable,
        [
            sys.executable,
            "-m",
            "gunicorn",
            "knowledge_agent.web.wsgi:application",
            "--bind",
            "0.0.0.0:8000",
            "--workers",
            "1",
            "--threads",
            "4",
            "--timeout",
            "90",
        ],
    )


if __name__ == "__main__":
    main()
