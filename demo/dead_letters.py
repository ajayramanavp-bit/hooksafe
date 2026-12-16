"""List or replay dead events.
Usage:  python demo/dead_letters.py list
        python demo/dead_letters.py replay evt_100
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("HOOKSAFE_BASE", "http://127.0.0.1:8000")
KEY = os.environ.get("HOOKSAFE_ADMIN_KEY", "dev-admin-key")

command = sys.argv[1] if len(sys.argv) > 1 else "list"
if command == "replay":
    request = urllib.request.Request(
        f"{BASE}/dead-letters/{sys.argv[2]}/replay/", data=b"", headers={"X-Admin-Key": KEY}, method="POST"
    )
else:
    request = urllib.request.Request(f"{BASE}/dead-letters/", headers={"X-Admin-Key": KEY})
try:
    with urllib.request.urlopen(request) as response:
        print(json.dumps(json.loads(response.read()), indent=2))
except urllib.error.HTTPError as error:
    print(error.code, error.read().decode())