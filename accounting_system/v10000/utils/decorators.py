from django.conf import settings
from django.http import JsonResponse
from django_ratelimit.decorators import ratelimit
from django.shortcuts import redirect
from django.urls import reverse
from functools import wraps
from ...models import Entity,ENTITY_PERMISSIONS

ENTITY_CODES = {perm["type"] for perm in ENTITY_PERMISSIONS}

def get_client_ip(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")

def perm_required(code, mode=None, redirect_url="dashboard", entity=None):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            if getattr(request.perm, code, False):
                return view_func(request, *args, **kwargs)
            
            if code == "entity_view" and entity:
                if request.perm.can_entity_view(Entity.objects.get(token=entity)):
                    return view_func(request, *args, **kwargs)

            if code in ENTITY_CODES:
                current_entity = request.session.get("entity_token")
                if current_entity and getattr(request.perm, code, False):
                    return view_func(request, *args, **kwargs)

            if mode == "json":
                return JsonResponse({
                    "status": "error",
                    "message": "You have no permission to perform this action."
                })
            
            return redirect(reverse(redirect_url))

        return wrapper
    return decorator

RATE_LIMIT = True

def rate_limit(method, rate):
    method = method.upper()
    if method not in ["GET", "POST", "ALL"]:
        raise ValueError("method must be GET, POST, or ALL")

    def decorator(view_func):
        if not RATE_LIMIT:
            return view_func
        
        ip_limited = ratelimit(key="ip",rate=rate,method=method,block=False,)(view_func)
        user_limited = ratelimit(key="user",rate=rate,method=method,block=False,)(ip_limited)

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            response = user_limited(request,*args,**kwargs)
            if getattr(request, "limited", False):
                return JsonResponse(
                    {"status": "error","message": "Try again later.",},
                    status=429,
                )
            return response
        return wrapper
    return decorator

def rate_limit_ip(method, rate):
    method = method.upper()
    if method not in ["GET", "POST", "ALL"]:
        raise ValueError("method must be GET, POST, or ALL")

    def decorator(view_func):
        if not RATE_LIMIT:
            return view_func
        
        ip_limited = ratelimit(key="ip",rate=rate,method=method,block=False,)(view_func)

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            response = ip_limited(request,*args,**kwargs)
            if getattr(request, "limited", False):
                return JsonResponse(
                    {"status": "error","message": "Try again later.",},
                    status=429,
                )
            return response
        return wrapper
    return decorator

def version_required(version):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            current_version = request.session.get("project_version",settings.PROJECT_VERSION)
            if current_version != version:
                return redirect("dashboard")

            return view(request, *args, **kwargs)
        return wrapper
    return decorator