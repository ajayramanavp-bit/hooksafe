import pytest
from django.conf import settings
from rest_framework.test import APIClient

from .models import WebhookEvent
from .worker import process_one

pytestmark = pytest.mark.django_db

ADMIN = {"HTTP_X_ADMIN_KEY": settings.HOOKSAFE_ADMIN_KEY}


@pytest.fixture
def client():
    return APIClient()


def make_event(event_id, status="pending"):
    return WebhookEvent.objects.create(
        event_id=event_id, payload={"id": event_id}, status=status, last_error="target is down"
    )


def test_list_shows_only_dead_events(client):
    make_event("evt_dead", status="dead")
    make_event("evt_ok", status="delivered")
    make_event("evt_waiting", status="pending")
    response = client.get("/dead-letters/", **ADMIN)
    assert response.status_code == 200
    assert [e["event_id"] for e in response.json()] == ["evt_dead"]


def test_list_without_admin_key_is_rejected(client):
    assert client.get("/dead-letters/").status_code == 401


def test_replay_without_admin_key_is_rejected(client):
    make_event("evt_dead", status="dead")
    assert client.post("/dead-letters/evt_dead/replay/").status_code == 401
    assert WebhookEvent.objects.get().status == "dead"


def test_replay_puts_dead_event_back_in_queue(client):
    event = make_event("evt_dead", status="dead")
    event.attempts = 5
    event.save()
    response = client.post("/dead-letters/evt_dead/replay/", **ADMIN)
    assert response.status_code == 200
    event.refresh_from_db()
    assert event.status == "pending"
    assert event.attempts == 0


def test_replayed_event_is_delivered_by_the_worker(client):
    make_event("evt_dead", status="dead")
    client.post("/dead-letters/evt_dead/replay/", **ADMIN)
    process_one(lambda event: None)
    assert WebhookEvent.objects.get().status == "delivered"


def test_cannot_replay_an_event_that_is_not_dead(client):
    make_event("evt_ok", status="delivered")
    assert client.post("/dead-letters/evt_ok/replay/", **ADMIN).status_code == 409


def test_replay_unknown_event_is_404(client):
    assert client.post("/dead-letters/nope/replay/", **ADMIN).status_code == 404