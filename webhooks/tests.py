import json

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from .models import WebhookEvent
from .signature import sign

URL = "/webhooks/"
BODY = json.dumps({"event": "invoice.paid", "id": "evt_1"}).encode()

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


def post(client, body, signature=None):
    headers = {}
    if signature is not None:
        headers["HTTP_X_SIGNATURE"] = signature
    return client.post(URL, data=body, content_type="application/json", **headers)


def signed(client, body):
    return post(client, body, "sha256=" + sign(settings.HOOKSAFE_SIGNING_SECRET, body))


def test_valid_signature_is_accepted(client):
    assert signed(client, BODY).status_code == 202


def test_missing_signature_is_rejected(client):
    assert post(client, BODY).status_code == 401


def test_wrong_signature_is_rejected(client):
    assert post(client, BODY, "sha256=" + "0" * 64).status_code == 401


def test_signature_for_a_different_body_is_rejected(client):
    sig = "sha256=" + sign(settings.HOOKSAFE_SIGNING_SECRET, b'{"event": "other"}')
    assert post(client, BODY, sig).status_code == 401


def test_signature_without_prefix_is_rejected(client):
    assert post(client, BODY, sign(settings.HOOKSAFE_SIGNING_SECRET, BODY)).status_code == 401


def test_valid_signature_but_not_json_is_400(client):
    assert signed(client, b"not json").status_code == 400


def test_accepted_event_is_saved(client):
    signed(client, BODY)
    assert WebhookEvent.objects.filter(event_id="evt_1").count() == 1


def test_same_event_sent_twice_is_saved_once(client):
    first = signed(client, BODY)
    second = signed(client, BODY)
    assert first.status_code == 202
    assert second.status_code == 200
    assert second.json() == {"status": "duplicate"}
    assert WebhookEvent.objects.count() == 1


def test_rejected_event_is_not_saved(client):
    post(client, BODY, "sha256=" + "0" * 64)
    assert WebhookEvent.objects.count() == 0


def test_event_without_id_is_400(client):
    assert signed(client, b'{"event": "x"}').status_code == 400