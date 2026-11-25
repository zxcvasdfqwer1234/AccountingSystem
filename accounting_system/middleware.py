from datetime import  datetime, timezone as dt_timezone
from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect
from django.utils import timezone
import logging
import os
from .models import set_current_user,WhitelistedIP,Entity_permission
from .common import forbidden_html
    
INACTIVITY_LIMIT = settings.INACTIVITY_LIMIT

class AutoLogoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        excluded_paths = {
            "/heartbeat/",
            "/v2/heartbeat/",
            "/logout/",
            "/v2/logout/",
        }

        logout_path = {
            "/logout/",
            "/v2/logout/",
        }
        
        if request.user.is_authenticated:
            if request.path not in excluded_paths:
                now = timezone.now()
                now_ts = now.timestamp()
                last_activity = request.session.get("last_activity")
                if last_activity:
                    last_dt = datetime.fromtimestamp(last_activity, tz=dt_timezone.utc)
                    elapsed = now - last_dt
                    if elapsed > INACTIVITY_LIMIT:
                        if request.path not in logout_path:
                            logout(request)
                            if request.path.startswith("/v2/"):
                                return redirect("v2_login")
                            return redirect("login")
                            
                request.session["last_activity"] = now_ts

        response = self.get_response(request)
        return response

class CurrentUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        set_current_user(request.user if request.user.is_authenticated else None)
        response = self.get_response(request)
        set_current_user(None)
        return response

def is_localhost(request):
    return request.META.get("REMOTE_ADDR") in ["127.0.0.1", "::1"]

class RestrictAdminMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/admin/") and not is_localhost(request):
            return HttpResponse(forbidden_html,status=403)
        return self.get_response(request)
    
class IPWhitelistMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = self.get_client_ip(request)

        if ip in ("127.0.0.1", "::1"):
            return self.get_response(request)

        if not WhitelistedIP.objects.filter(ip_address=ip, status="active").exists():
            return HttpResponseForbidden("Access denied: IP not whitelisted")

        return self.get_response(request)

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR")

class Perms:
    def __init__(self):
        self._perms = {}
        self._entity_views = set()
        self._all = False

    def add(self, code):
        self._perms[code] = True

    def add_entity_view(self, entity_token):
        self._entity_views.add(str(entity_token))

    def set_all(self):
        self._all = True

    def __getattr__(self, name):
        if self._all:
            return True

        return self._perms.get(name, False)
    
    def can_entity_view(self, entity):
        return str(entity.token) in self._entity_views

class PermissionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self,request):
        loadPermissions(request)
        return self.get_response(request)

def loadPermissions(request):
    request.perm=Perms()

    if not request.user.is_authenticated:
        return

    profile=getattr(request.user,"profile",None)
    current_entity=request.session.get("entity_token")
    
    if request.user.is_superuser:
        request.perm.set_all()
        return

    if profile:
        permissions=Entity_permission.objects.filter(profile=profile).select_related("entity")

        for p in permissions:
            if p.entity is None:
                request.perm.add(p.code)

            elif p.code=="entity_view":
                request.perm.add_entity_view(p.entity.token)

            elif current_entity and str(p.entity.token)==str(current_entity):
                request.perm.add(p.code)


request_logger = logging.getLogger("accounting.requests")

class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        if os.environ.get("RUN_MAIN") != "true" and settings.DEBUG:
            request_logger.info(
                '[%s] "%s %s %s" %s',
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                request.method,
                request.get_full_path(),
                request.META.get("SERVER_PROTOCOL"),
                response.status_code,
            )

        return response