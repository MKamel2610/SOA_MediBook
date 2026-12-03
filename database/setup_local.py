"""Set up the local MediBook database from the repository checkout."""

import os
from pathlib import Path
import secrets
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def ensure_local_env():
    env_path = ROOT / ".env"
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    for key in ("DB_PASSWORD", "MYSQL_ROOT_PASSWORD"):
        template = template.replace(f"{key}=\n", f"{key}={secrets.token_hex(24)}\n")

    try:
        fd = os.open(env_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    with os.fdopen(fd, "w", encoding="utf-8") as env_file:
        env_file.write(template)
    print("Created .env with local MySQL passwords.", flush=True)


def main():
    ensure_local_env()
    try:
        subprocess.run(["docker", "compose", "up", "-d", "--wait", "mysql"], cwd=ROOT, check=True)
    except FileNotFoundError:
        raise SystemExit("Docker Compose is required to start the local MySQL container.")
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode)
    print("MediBook MySQL is ready. See README.md for service setup.")


if __name__ == "__main__":
    main()
