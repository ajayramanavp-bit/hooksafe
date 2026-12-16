from django.urls import path

from .dead_letters import DeadLetterList, ReplayDeadLetter
from .views import ReceiveWebhook

urlpatterns = [
    path("webhooks/", ReceiveWebhook.as_view(), name="receive-webhook"),
    path("dead-letters/", DeadLetterList.as_view(), name="dead-letters"),
    path("dead-letters/<str:event_id>/replay/", ReplayDeadLetter.as_view(), name="replay"),
]