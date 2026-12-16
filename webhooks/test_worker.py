from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from .models import WebhookEvent
from .worker import MAX_ATTEMPTS, backoff_seconds, process_one

pytestmark = pytest.mark.django_db


def make_event(event_id="evt_1"):
    return WebhookEvent.objects.create(event_id=event_id, payload={"id": event_id})


def ok(event):
    return None


def failing(event):
    raise ConnectionError("target is down")


def test_successful_delivery_marks_event_delivered():
    make_event()
    process_one(ok)
    event = WebhookEvent.objects.get()
    assert event.status == "delivered"
    assert event.attempts == 1
    assert event.delivered_at is not None


def test_nothing_to_do_returns_none():
    assert process_one(ok) is None


def test_failure_keeps_event_pending_and_schedules_retry():
    make_event()
    before = timezone.now()
    process_one(failing)
    event = WebhookEvent.objects.get()
    assert event.status == "pending"
    assert event.attempts == 1
    assert event.last_error == "target is down"
    assert event.next_attempt_at > before + timedelta(seconds=1)


def test_event_not_due_yet_is_skipped():
    event = make_event()
    event.next_attempt_at = timezone.now() + timedelta(hours=1)
    event.save()
    assert process_one(ok) is None
    assert WebhookEvent.objects.get().attempts == 0


def test_backoff_doubles_each_time():
    assert [backoff_seconds(n) for n in (1, 2, 3, 4)] == [2, 4, 8, 16]


def test_event_becomes_dead_after_max_attempts():
    make_event()
    for _ in range(MAX_ATTEMPTS):
        WebhookEvent.objects.update(next_attempt_at=timezone.now())  # pretend the wait is over
        process_one(failing)
    event = WebhookEvent.objects.get()
    assert event.status == "dead"
    assert event.attempts == MAX_ATTEMPTS


def test_delivered_event_is_never_sent_again():
    make_event()
    process_one(ok)
    assert process_one(ok) is None


@pytest.mark.skipif(connection.vendor != "postgresql", reason="row locking needs PostgreSQL")
@pytest.mark.django_db(transaction=True)
def test_two_workers_never_take_the_same_event():
    import threading

    for i in range(6):
        make_event(f"evt_{i}")
    taken = []

    def slow_deliver(event):
        import time

        taken.append(event.event_id)
        time.sleep(0.3)  # keep the row locked so the other worker overlaps

    def worker():
        while process_one(slow_deliver):
            pass

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(taken) == [f"evt_{i}" for i in range(6)]  # each exactly once