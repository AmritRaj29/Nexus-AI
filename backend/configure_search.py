from pathlib import Path
from getpass import getpass
import re
from dotenv import set_key


def configure():
    print(
        "Optional SerpApi mode for DuckDuckGo and Brave. A separate Brave API key takes priority."
    )
    print(
        "Web queries, including Auto searches, may be sent to SerpApi and use your quota."
    )
    print("The key stays in backend/.env in plain text. Do not share this file.")
    print("Get your key at https://serpapi.com/manage-api-key")
    if (
        input("Open the SerpApi key page in your browser? [y/N] ").strip().lower()
        == "y"
    ):
        import webbrowser

        webbrowser.open("https://serpapi.com/manage-api-key")
    key = getpass(
        "Paste your key here (hidden), type REMOVE to disable, or Enter to cancel: "
    ).strip()
    if not key:
        return
    if key == "REMOVE":
        key = ""
    elif not re.fullmatch(r"[a-zA-Z0-9_-]{20,200}", key):
        raise SystemExit("Invalid key format. No changes made.")
    path = Path(__file__).with_name(".env")
    set_key(str(path), "NEXUS_SERPAPI_KEY", key)
    print("Saved. Restart NEXUS to load the updated settings.")
    if (
        key
        and input("Test both engines now? May use two searches. [y/N] ").strip().lower()
        == "y"
    ):
        import subprocess
        import sys

        raise SystemExit(
            subprocess.call(
                [sys.executable, "check_provider.py", "both"], cwd=path.parent
            )
        )


if __name__ == "__main__":
    configure()
