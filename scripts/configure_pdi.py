"""Generate an ignored PDI profile. No network calls or administrator credentials."""

import os
import re
import secrets
from pathlib import Path


def main() -> None:
    target = Path(".env.live")
    host = input("Personal developer instance URL: ").strip().rstrip("/")
    if not re.fullmatch(r"https://dev[0-9]+\.service-now\.com", host):
        raise SystemExit("Enter an HTTPS developer instance origin without a path.")
    if target.exists():
        raise SystemExit("Existing .env.live preserved.")
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
        print(
            "FP_MODE=servicenow",
            "FP_DB=.local/" + host.split("//")[1].split(".")[0] + ".sqlite",
            "FP_MODEL=rules",
            "FP_EVIDENCE=mcp",
            "MAINTAINIQ_PATH=../maintainIQ",
            "FP_USER=dispatcher",
            "FP_PASSWORD=" + secrets.token_urlsafe(32),
            "SN_URL=" + host,
            "SN_USER=fieldpilot.api",
            "SN_PASSWORD=Fp7!" + secrets.token_urlsafe(30),
            sep="\n",
            file=out,
        )
    print("Private profile created. No remote changes made. See docs/integration.md.")


if __name__ == "__main__":
    main()
