import hmac
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .dead_letters import requeue
from .models import WebhookEvent


def key_is_valid(request):
    given = request.GET.get("key") or request.POST.get("key") or ""
    return hmac.compare_digest(given, settings.HOOKSAFE_ADMIN_KEY)


def denied():
    return HttpResponse("Admin key required. Open /dashboard/?key=YOUR_KEY", status=401)


def short_time(seconds):
    """12 -> '12s', 125 -> '2m', 7300 -> '2h'."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    return f"{seconds // 3600}h"


CHART_MINUTES = 30
STATUSES = ["pending", "delivered", "dead"]


def chart_data(now):
    """Events received per minute over the last 30 minutes, as bar heights."""
    start = now - timedelta(minutes=CHART_MINUTES)
    counts = [0] * CHART_MINUTES
    received_times = WebhookEvent.objects.filter(received_at__gte=start).values_list("received_at", flat=True)
    for received in received_times:
        minute = int((received - start).total_seconds() // 60)
        counts[min(minute, CHART_MINUTES - 1)] += 1
    biggest = max(counts) or 1
    return [
        {
            "count": count,
            "height": round(count / biggest * 100) if count else 0,
            "minutes_ago": CHART_MINUTES - position,
        }
        for position, count in enumerate(counts)
    ]


def dashboard(request):
    if not key_is_valid(request):
        return denied()
    key = request.GET["key"]
    status_filter = request.GET.get("status", "")
    search = request.GET.get("q", "").strip()

    counts = {row["status"]: row["n"] for row in WebhookEvent.objects.values("status").annotate(n=Count("id"))}
    total = sum(counts.values())
    finished = counts.get("delivered", 0) + counts.get("dead", 0)
    success_rate = round(counts.get("delivered", 0) / finished * 100) if finished else None

    now = timezone.now()
    queryset = WebhookEvent.objects.order_by("-received_at")
    if status_filter in STATUSES:
        queryset = queryset.filter(status=status_filter)
    if search:
        queryset = queryset.filter(event_id__icontains=search)
    events = list(queryset[:50])
    for e in events:
        e.received_ago = short_time((now - e.received_at).total_seconds())
        e.retry_in = short_time((e.next_attempt_at - now).total_seconds())
        if e.delivered_at:
            e.delivered_ago = short_time((now - e.delivered_at).total_seconds())

    def tab(label, value, count):
        params = {"key": key, "status": value, "q": search}
        return {
            "label": label,
            "count": count,
            "active": status_filter == value,
            "url": "?" + urlencode({k: v for k, v in params.items() if v}),
        }

    tabs = [tab("All", "", total)] + [tab(s.capitalize(), s, counts.get(s, 0)) for s in STATUSES]
    context = {
        "key": key,
        "status_filter": status_filter,
        "search": search,
        "tabs": tabs,
        "pending": counts.get("pending", 0),
        "delivered": counts.get("delivered", 0),
        "dead": counts.get("dead", 0),
        "success_rate": success_rate,
        "chart": chart_data(now),
        "events": events,
    }
    return render(request, "webhooks/dashboard.html", context)


@require_POST
def replay(request, event_id):
    if not key_is_valid(request):
        return denied()
    event = get_object_or_404(WebhookEvent, event_id=event_id)
    if event.status == "dead":
        requeue(event)
    return redirect("/dashboard/?" + urlencode({"key": request.POST["key"]}))