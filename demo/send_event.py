"""Send one signed webhook to HookSafe.   Usage: python demo/send_event.py evt_100"""
import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.request

SECRET = os.environ.get("HOOKSAFE_SIGNING_SECRET", "dev-secret-change-me")
URL = os.environ.get("HOOKSAFE_URL", "http://127.0.0.1:8000/webhooks/")

event_id = sys.argv[1] if len(sys.argv) > 1 else "evt_demo"
body = json.dumps({"id": event_id, "event": "invoice.paid", "amount": 499}).encode()
signature = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()

request = urllib.request.Request(
    URL, data=body, headers={"Content-Type": "application/json", "X-Signature": signature}, method="POST"
)
try:
    with urllib.request.urlopen(request) as response:
        print(response.status, response.read().decode())
except urllib.error.HTTPError as error:
    print(error.code, error.read().decode())