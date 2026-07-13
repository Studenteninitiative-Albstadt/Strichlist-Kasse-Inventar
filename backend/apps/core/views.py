from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Liveness probe — used by the container healthcheck and uptime checks.

    Intentionally reveals nothing beyond service liveness (pre-login surface).
    """
    return Response({"status": "ok", "service": "sia-backend", "version": "0.1.0"})
