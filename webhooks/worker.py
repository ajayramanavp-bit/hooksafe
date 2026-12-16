from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .delivery import deliver as default_deliver
from .models import WebhookEvent

MAX_ATTEMPTS = 5
BASE_DELAY_SECONDS = 2


def backoff_seconds(attempts):
    """Wait time after a failed attempt: 2s, 4s, 8s, 16s... (doubles each time)."""
    return BASE_DELAY_SECONDS * 2 ** (attempts - 1)


def process_one(deliver=default_deliver):
    """Take one due event, try to deliver it, record the result.

    Returns the event, or None if nothing was due.
    """
    with transaction.atomic():
        # skip_locked: if another worker already holds this row, skip it and
        # take the next one. Two workers can therefore never send the same event.
        event = (
            WebhookEvent.objects.select_for_update(skip_locked=True)
            .filter(status="pending", next_attempt_at__lte=timezone.now())
            .order_by("next_attempt_at")
            .first()
        )
        if event is None:
            return None

        event.attempts += 1
        try:
            deliver(event)
        except Exception as error:
            event.last_error = str(error)[:500]
            if event.attempts >= MAX_ATTEMPTS:
                event.status = "dead"
            else:
                wait = backoff_seconds(event.attempts)
                event.next_attempt_at = timezone.now() + timedelta(seconds=wait)
        else:
            event.status = "delivered"
            event.delivered_at = timezone.now()
        event.save()
        return event