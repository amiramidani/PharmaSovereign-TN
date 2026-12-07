"""Server-Sent Events: new cold-chain readings and anomalies, scoped by role."""
import json
import time

from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_GET
from rest_framework.exceptions import APIException
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import AnomalyAndForecastEvent, ColdChainReading
from .permissions import scope_queryset

DURATION_SECONDS = 90


def sse(name, data):
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def scoped(model, user):
    return scope_queryset(model.objects.all(), user,
                          "batch__current_node_id", "batch__current_node__governorate")


def last_pk(queryset):
    return queryset.order_by("-pk").values_list("pk", flat=True).first() or 0


def events(user, duration=DURATION_SECONDS, interval=1.0):
    readings = scoped(ColdChainReading, user)
    anomalies = scoped(AnomalyAndForecastEvent, user)
    reading_id, anomaly_id = last_pk(readings), last_pk(anomalies)
    yield sse("ready", {"duration": duration})
    end = time.monotonic() + duration
    while time.monotonic() < end:
        for r in readings.filter(pk__gt=reading_id).order_by("pk")[:200]:
            reading_id = r.pk
            yield sse("reading", {"batch": r.batch_id, "timestamp": r.timestamp.isoformat(),
                                  "temperature_c": r.temperature_c})
        for a in anomalies.filter(pk__gt=anomaly_id).order_by("pk")[:200]:
            anomaly_id = a.pk
            yield sse("anomaly", {"id": a.pk, "batch": a.batch_id,
                                  "type": a.anomaly_type, "severity": a.severity})
        yield ": keep-alive\n\n"
        time.sleep(interval)
    yield sse("end", {})


@require_GET
def stream_view(request):
    try:
        auth = JWTAuthentication().authenticate(request)
    except APIException:
        auth = None
    if auth is None:
        return JsonResponse({"detail": "Authentication required."}, status=401)
    response = StreamingHttpResponse(events(auth[0]), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    return response
