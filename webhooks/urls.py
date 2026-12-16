from django.urls import path

from . import dashboard
from .dead_letters import DeadLetterList, ReplayDeadLetter
from .views import ReceiveWebhook

urlpatterns = [
    path("webhooks/", ReceiveWebhook.as_view(), name="receive-webhook"),
    path("dead-letters/", DeadLetterList.as_view(), name="dead-letters"),
    path("dead-letters/<str:event_id>/replay/", ReplayDeadLetter.as_view(), name="replay"),
    path("dashboard/", dashboard.dashboard, name="dashboard"),
    path("dashboard/replay/<str:event_id>/", dashboard.replay, name="dashboard-replay"),
]