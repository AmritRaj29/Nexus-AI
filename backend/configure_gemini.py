"""Optional local setup. Never print the key or include it in subprocess arguments."""

from getpass import getpass
from pathlib import Path
from dotenv import set_key
import re
import webbrowser


def configure():
    print(
        "Gemini is optional. Google may bill your account for requests, including video."
    )
    print("Your key is stored in plaintext in backend/.env. Keep that file private.")
    if input("Open Google AI Studio for a key? [y/N] ").strip().lower() == "y":
        webbrowser.open("https://aistudio.google.com/apikey")
    key = getpass(
        "Paste key (hidden), REMOVE to disconnect or Enter to cancel: "
    ).strip()
    if not key:
        return
    if key == "REMOVE":
        key = ""
    elif not re.fullmatch(r"[A-Za-z0-9_.-]{20,300}", key):
        raise SystemExit("Unexpected key format. Nothing changed.")
    set_key(str(Path(__file__).with_name(".env")), "GEMINI_API_KEY", key)
    print("Saved. Restart NEXUS. Use Model hub to select a Google model.")


if __name__ == "__main__":
    configure()
