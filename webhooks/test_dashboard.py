import pytest
from django.conf import settings
from django.test import Client

from .models import WebhookEvent

pytestmark = pytest.mark.django_db

KEY = settings.HOOKSAFE_ADMIN_KEY


def make_event(event_id, status="pending"):
    return WebhookEvent.objects.create(event_id=event_id, payload={"id": event_id}, status=status)


def test_dashboard_without_key_is_rejected():
    assert Client().get("/dashboard/").status_code == 401


def test_dashboard_with_wrong_key_is_rejected():
    assert Client().get("/dashboard/?key=wrong").status_code == 401


def test_dashboard_shows_events_and_counts():
    make_event("evt_a", "delivered")
    make_event("evt_b", "dead")
    response = Client().get(f"/dashboard/?key={KEY}")
    assert response.status_code == 200
    html = response.content.decode()
    assert "evt_a" in html and "evt_b" in html
    assert response.context["delivered"] == 1
    assert response.context["dead"] == 1
    assert response.context["pending"] == 0


def test_replay_button_only_appears_for_dead_events():
    make_event("evt_ok", "delivered")
    html = Client().get(f"/dashboard/?key={KEY}").content.decode()
    assert "Replay</button>" not in html
    make_event("evt_dead", "dead")
    html = Client().get(f"/dashboard/?key={KEY}").content.decode()
    assert "Replay</button>" in html


def test_replay_from_dashboard_requeues_and_redirects_back():
    make_event("evt_dead", "dead")
    response = Client().post("/dashboard/replay/evt_dead/", {"key": KEY})
    assert response.status_code == 302
    assert response.url.startswith("/dashboard/?key=")
    assert WebhookEvent.objects.get().status == "pending"


def test_replay_without_key_does_nothing():
    make_event("evt_dead", "dead")
    assert Client().post("/dashboard/replay/evt_dead/", {"key": "wrong"}).status_code == 401
    assert WebhookEvent.objects.get().status == "dead"


def test_replay_ignores_events_that_are_not_dead():
    make_event("evt_ok", "delivered")
    Client().post("/dashboard/replay/evt_ok/", {"key": KEY})
    assert WebhookEvent.objects.get().status == "delivered"


def test_replay_get_is_not_allowed():
    make_event("evt_dead", "dead")
    assert Client().get(f"/dashboard/replay/evt_dead/?key={KEY}").status_code == 405


def test_filter_by_status_shows_only_that_status():
    make_event("evt_a", "delivered")
    make_event("evt_b", "dead")
    response = Client().get(f"/dashboard/?key={KEY}&status=dead")
    assert [e.event_id for e in response.context["events"]] == ["evt_b"]


def test_search_matches_part_of_the_event_id():
    make_event("evt_apple", "delivered")
    make_event("evt_banana", "delivered")
    response = Client().get(f"/dashboard/?key={KEY}&q=app")
    assert [e.event_id for e in response.context["events"]] == ["evt_apple"]


def test_success_rate_is_delivered_out_of_finished():
    for i in range(3):
        make_event(f"evt_ok{i}", "delivered")
    make_event("evt_dead", "dead")
    make_event("evt_waiting", "pending")  # unfinished events do not count
    assert Client().get(f"/dashboard/?key={KEY}").context["success_rate"] == 75


def test_success_rate_is_none_when_nothing_has_finished():
    make_event("evt_waiting", "pending")
    assert Client().get(f"/dashboard/?key={KEY}").context["success_rate"] is None


def test_chart_has_one_bar_per_minute_and_counts_new_events():
    make_event("evt_new")
    chart = Client().get(f"/dashboard/?key={KEY}").context["chart"]
    assert len(chart) == 30
    assert sum(bar["count"] for bar in chart) == 1
    assert chart[-1]["count"] == 1  # received just now = the last bar