import json

from django.conf import settings
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import WebhookEvent
from .signature import is_valid_signature


class ReceiveWebhook(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        # Use the RAW body: the signature is computed over the exact bytes sent.
        body = request.body
        header = request.headers.get("X-Signature")
        if not is_valid_signature(settings.HOOKSAFE_SIGNING_SECRET, body, header):
            return Response({"error": "invalid signature"}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            data = json.loads(body)
        except ValueError:
            return Response({"error": "body is not valid JSON"}, status=status.HTTP_400_BAD_REQUEST)
        event_id = data.get("id") if isinstance(data, dict) else None
        if not event_id:
            return Response({"error": "missing event id"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                WebhookEvent.objects.create(event_id=event_id, payload=data)
        except IntegrityError:
            # Same event id arrived before: do not save or process it again.
            return Response({"status": "duplicate"}, status=status.HTTP_200_OK)
        return Response({"status": "accepted"}, status=status.HTTP_202_ACCEPTED)