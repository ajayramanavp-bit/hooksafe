import json
import urllib.request

from django.conf import settings


def deliver(event):
    """Send the event's payload to the target URL.

    Raises an exception if the target is down or answers with an error
    (urllib raises for 4xx/5xx), which tells the worker to retry later.
    """
    request = urllib.request.Request(
        settings.HOOKSAFE_TARGET_URL,
        data=json.dumps(event.payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5):
        pass