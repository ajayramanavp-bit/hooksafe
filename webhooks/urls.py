from django.urls import path

from .views import ReceiveWebhook

urlpatterns = [path("webhooks/", ReceiveWebhook.as_view(), name="receive-webhook")]
