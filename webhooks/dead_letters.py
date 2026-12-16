import hmac

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import WebhookEvent

def requeue(event):
    """Put an event back in the queue so the worker delivers it again."""
    event.status = "pending"
    event.attempts = 0
    event.next_attempt_at = timezone.now()
    event.save()


def has_admin_key(request):
    given = request.headers.get("X-Admin-Key", "")
    return hmac.compare_digest(given, settings.HOOKSAFE_ADMIN_KEY)


class DeadLetterList(APIView):
    """GET /dead-letters/ : events that failed every retry."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        if not has_admin_key(request):
            return Response({"error": "admin key required"}, status=status.HTTP_401_UNAUTHORIZED)
        events = WebhookEvent.objects.filter(status="dead").order_by("received_at")
        data = [
            {
                "event_id": e.event_id,
                "attempts": e.attempts,
                "last_error": e.last_error,
                "received_at": e.received_at,
            }
            for e in events
        ]
        return Response(data)


class ReplayDeadLetter(APIView):
    """POST /dead-letters/<event_id>/replay/ : put a dead event back in the queue."""

    authentication_classes = []
    permission_classes = []

    def post(self, request, event_id):
        if not has_admin_key(request):
            return Response({"error": "admin key required"}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            event = WebhookEvent.objects.get(event_id=event_id)
        except WebhookEvent.DoesNotExist:
            return Response({"error": "event not found"}, status=status.HTTP_404_NOT_FOUND)
        if event.status != "dead":
            return Response(
                {"error": f"only dead events can be replayed (this one is {event.status})"},
                status=status.HTTP_409_CONFLICT,
            )
        
        
        requeue(event)  
        return Response({"status": "queued for replay"})