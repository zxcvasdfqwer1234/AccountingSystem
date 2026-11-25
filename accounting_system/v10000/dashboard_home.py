from datetime import datetime, timezone as dt_timezone
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.signing import TimestampSigner
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET
from ..models import Profile
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getPermittedEntities
from .utils.decorators import rate_limit
import requests
signer = TimestampSigner()
                        
CLIENT_HEADER = "X-Client-App"
CLIENT_HEADER_VALUE = "AccountingDesktop"

INACTIVITY_LIMIT = settings.INACTIVITY_LIMIT

@require_GET
@rate_limit("ALL", "60/m")
def heartbeat(request):
    return heartbeat_helper(request)

def heartbeat_helper(request):
    if request.user.is_authenticated:
        now = timezone.now()
        last_activity = request.session.get("last_activity")
        if last_activity:
            last_dt = datetime.fromtimestamp(last_activity, tz=dt_timezone.utc)
            elapsed = now - last_dt
            if elapsed > INACTIVITY_LIMIT:
                return JsonResponse({"logout": True})
    return JsonResponse({"logout": False})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def dashboard_view(request):
    user = request.user

    try:
        profile = user.profile
    except Profile.DoesNotExist:
        if user.is_superuser:
            profile = Profile.objects.create(
                user=user,
                username=user.username,
                fullname="Administrator",
                position="Administrator",
                office="Administrator"
            )
        else:
            profile = None

    if profile and not profile.password_changed in ["true","True",True]:
        return redirect("user_view")
            
    entities = getPermittedEntities(request)

    breadcrumbs = updateBreadcrumbs(request, "Home", url=None, reset=True)
    context = {
        'entities': entities,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    }
    return render(request, 'home.html', context)

@csrf_protect
@rate_limit("ALL", "60/m")
def verse(request):
    fallback = (
        "John 3:16 — For God so loved the world, as to give his only begotten Son; "
        "that whosoever believeth in him, may not perish, but may have life everlasting."
    )

    try:
        response = requests.get("https://bible-api.com/?random=verse&translation=dra",timeout=10)
        data = response.json()
        reference = data.get("reference", "").strip()
        if not reference:
            return JsonResponse({"verse": fallback,"default": fallback})
        chapter = reference.rsplit(":", 1)[0]
        response = requests.get(f"https://bible-api.com/{chapter.replace(' ', '%20')}?translation=dra",timeout=10)
        data = response.json()
        verse_text = data.get("text", "").strip()
        if verse_text:
            return JsonResponse({"verse": f"{chapter} — {verse_text}","default": fallback})
        return JsonResponse({"verse": fallback,"default": fallback})
    except Exception:
        return JsonResponse({"verse": fallback,"default": fallback})
