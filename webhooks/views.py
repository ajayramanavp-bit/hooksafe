import json

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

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
            json.loads(body)
        except ValueError:
            return Response({"error": "body is not valid JSON"}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"status": "accepted"}, status=status.HTTP_202_ACCEPTED)
