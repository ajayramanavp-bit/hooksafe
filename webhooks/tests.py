import json

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from .signature import sign

URL = "/webhooks/"
BODY = json.dumps({"event": "invoice.paid", "id": "evt_1"}).encode()


@pytest.fixture
def client():
    return APIClient()


def post(client, body, signature=None):
    headers = {}
    if signature is not None:
        headers["HTTP_X_SIGNATURE"] = signature
    return client.post(URL, data=body, content_type="application/json", **headers)


def test_valid_signature_is_accepted(client):
    sig = "sha256=" + sign(settings.HOOKSAFE_SIGNING_SECRET, BODY)
    assert post(client, BODY, sig).status_code == 202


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
    bad = b"not json"
    sig = "sha256=" + sign(settings.HOOKSAFE_SIGNING_SECRET, bad)
    assert post(client, bad, sig).status_code == 400
