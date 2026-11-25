from datetime import timedelta
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.timezone import now
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from pathlib import Path
from .forms_admin import admin_user_username,admin_user_save,admin_user_remove,admin_storage_remove
from .dashboard_logs import create_log
from ..models import Profile, WhitelistedIP,Entity_permission,File_storage,MAIN_PERMISSIONS
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,getClientIP
from .utils.decorators import perm_required,rate_limit
import string

DEFAULT_PASSWORD = settings.DEFAULT_USER_PASSWORD

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("admin_view")
def admin_view(request):
    creator_id = request.user.profile.created_by.user.id if request.user.profile.created_by else None
    excluded_ids = [request.user.id]
    if creator_id:
        excluded_ids.append(creator_id)

    admin_ids = User.objects.filter(is_superuser=True).exclude(
        id__in=Profile.objects.filter(created_by=request.user.profile).values_list('user_id', flat=True)
    ).values_list('id', flat=True)
    excluded_ids.extend(admin_ids)
    profiles = Profile.objects.exclude(user_id__in=excluded_ids).order_by("fullname")

    sessions = Session.objects.filter(expire_date__gte=timezone.now())
    active_user_ids = []
    for session in sessions:
        data = session.get_decoded()
        uid = data.get('_auth_user_id')
        if uid:
            active_user_ids.append(int(uid))

    for i in profiles: 
        i.client_ip = getClientIP(request) 
        i.is_logged_in = i.user.id in active_user_ids

    storages = File_storage.objects.all()
      
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("admin_panel_list.html", {"profiles": profiles}, request=request)
        html_storage = render_to_string("admin_address_list.html", {"storages": storages}, request=request)
        return JsonResponse({"html_body": html_body, "html_storage": html_storage})
    
    breadcrumbs = updateBreadcrumbs(request, "Admin Panel", url=reverse('admin_view'))
    return render(request, 'admin_panel.html',{
        'profiles': profiles,
        'storages': storages,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def admin_get(request):
    result = None
    message = ""
    if request.method == "POST":
        result,profile,message = admin_save_helper(request)
        if result == "success":
            modal = profile.fullname
            mode = "view"
            token = profile.token
            permit = Entity_permission.objects.filter(profile=profile, entity=None)
            permitted = set(permit.values_list("code", flat=True)) if permit else set()
    else:
        token = request.GET.get("token")
        profile = fetchObject(token,Profile.objects)
        if profile:
            modal = profile.fullname
            mode = request.GET.get("mode")
            permit = Entity_permission.objects.filter(profile=profile, entity=None)
            permitted = set(permit.values_list("code", flat=True)) if permit else set()
        else:
            modal = "Add New User"
            mode = "add"
            permitted = set()

    context = {
        'modal_title': modal,
        'mode': mode,
        'profile': profile,
        "permissions": MAIN_PERMISSIONS,
        "permitted": permitted,
        "token": token,
    }
    html_modal = render_to_string("admin_panel_new_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})
    
def admin_save_helper(request,postData=None):
    try:
        form = admin_user_save(request.POST) if not postData else admin_user_save(postData)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            raise Exception(error_messages)
        
        token = request.POST.get("token") if not postData else postData.get("token")
        permissions = request.POST.getlist("permissions") if not postData else postData.getlist("permissions")
        profile = fetchObject(token,Profile.objects)
        with transaction.atomic():
            data = form.mapped_data
            fullname = data["fullname"]
            position = data["position"]
            office = data["office"]
            
            valid_permissions = [item["type"] for item in MAIN_PERMISSIONS]

            for code in permissions:
                if not code in valid_permissions:
                    raise Exception("An invalid permission has been detected. Changes not saved")
            
            if profile:
                p_checked = permCheck(request, "user_edit", mode="json")
                if p_checked is not True:
                    return p_checked 

            log = create_log(request,None,"profile","update","",profile) if profile else None
            if not profile:
                p_checked = permCheck(request, "user_add", mode="json")
                if p_checked is not True:
                    return p_checked 
                form = admin_user_username(request.POST) if not postData else admin_user_username(postData)
                if not form.is_valid():
                    error_messages = [
                        f"{form.fields[fields].label}: {err}"
                        for fields, errors in form.errors.items()
                        for err in errors
                    ]
                    raise Exception(error_messages)
                
                username = form.cleaned_data["username"]
                user = User.objects.create_user(username=username,password=DEFAULT_PASSWORD)
                user.is_superuser = False
                user.save()
                profile = user.profile
                profile.created_by_id = request.user.id

            save_user_permissions(request,profile, permissions)
                    
            profile.fullname = fullname
            profile.position = position
            profile.office = office
            profile.save()
            
            if log:
                create_log(request,None,"profile","update","",profile,log)
            else:
                create_log(request,None,"profile","add","",profile)

            return "success", profile, f"{fullname} has been saved"
    except Exception as e:
        return "error", None, str(e)

def save_user_permissions(request,profile, permissions, entity=None):
    p_checked = permCheck(request, "user_permission", mode="json", entity=entity)
    if p_checked is not True:
        return 
    
    valid_permissions = [item["type"] for item in MAIN_PERMISSIONS]

    for code in permissions:
        if code not in valid_permissions:
            raise Exception("Invalid permission")

    Entity_permission.objects.filter(profile=profile,entity=entity).exclude(code__in=permissions).delete()
    existing = set(Entity_permission.objects.filter(profile=profile,entity=entity).values_list("code", flat=True))

    for code in permissions:
        if code not in existing:
            Entity_permission.objects.create(
                profile=profile,
                entity=entity,
                code=code
            )

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("user_reset", mode="json")
def admin_reset(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        result,profile,message=admin_reset_helper(request,token)
        return JsonResponse({"status":result,"message": message}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to reset user"})

def admin_reset_helper(request,token):
    try:
        profile = fetchObject(token,Profile.objects)
        if not profile:
            raise Exception("Cannot find user")

        with transaction.atomic():
            profile.user.set_password(DEFAULT_PASSWORD)
            profile.user.save()
            profile.password_changed = False
            profile.save()
            create_log(request,None,"profile","update","reset",profile)
            return "success", profile, f"{profile.fullname} password has been resetted to default"
    except Exception as e:
        return "error", None, str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("user_logout", mode="json")
def admin_logout(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        result,profile,message=admin_logout_helper(request,token)
        return JsonResponse({"status":result,"message": message}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to logged out user"})

def admin_logout_helper(request,token):
    try:
        profile = fetchObject(token,Profile.objects)
        if not profile:
            raise Exception("Cannot find user")
        
        with transaction.atomic():
            profile.locked = None
            profile.save(update_fields=["locked"])
            sessions = Session.objects.filter(expire_date__gte=timezone.now())
            for session in sessions:
                data = session.get_decoded()
                if data.get('_auth_user_id') == str(profile.user.id):
                    session.delete()
            create_log(request,None,"profile","logout","",profile)
            return "success", profile, f"{profile.fullname} has been logged out"
    except Exception as e:
        return "error", None, str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("user_toggle", mode="json")
def admin_deact(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        result,profile,message=admin_deact_helper(request,token)
        return JsonResponse({"status":result,"message": message}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to deactivate user"})

def admin_deact_helper(request,token):
    try:
        profile = fetchObject(token,Profile.objects)
        if not profile:
            raise Exception("Cannot find user")
        with transaction.atomic():
            profile.user.is_active = False
            profile.user.save()
            create_log(request,None,"profile","disable","",profile)
            return "success", profile, f"{profile.fullname} has been deactivated"
    except Exception as e:
        return "error", None, str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("user_toggle", mode="json")
def admin_react(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        result,profile,message=admin_react_helper(request,token)
        return JsonResponse({"status":result,"message": message}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to activate user"})

def admin_react_helper(request,token):
    try:
        profile = fetchObject(token,Profile.objects)
        if not profile:
            raise Exception("Cannot find user")
        with transaction.atomic():
            profile.user.is_active = True
            profile.user.save()
            create_log(request,None,"profile","enable","",profile)
            return "success", profile, f"{profile.fullname} has been activated"
    except Exception as e:
        return "error", None, str(e)
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("user_delete", mode="json")
def admin_delete(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        result,message=admin_react_helper(request,token)
        return JsonResponse({"status":result,"message": message}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to remove user"})

def admin_delete_helper(request,token,postData=None):
    try:
        profile = fetchObject(token,Profile.objects)
        if not profile:
            raise Exception("Cannot find user")
        
        form = admin_user_remove(profile,request.POST) if not postData else admin_user_remove(profile,postData)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            raise Exception(error_messages)
        
        with transaction.atomic():
            create_log(request,None,"profile","delete","",profile)
            name=profile.fullname
            profile.user.delete()
            return "success", f"{name} has been deleted"
    except ProtectedError:
        return "error", "User is protected"
    except Exception as e:
        return "error", str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("ip_toggle", mode="json")
def ip_enable(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        device = fetchObject(token,WhitelistedIP.objects)
        if device:
            try:
                with transaction.atomic():
                    device.status = "active"
                    device.allowed_until = timezone.now() + timedelta(days=30)
                    device.save()
                    create_log(request,None,"ip","","",device)
                    return JsonResponse({"status":"success","message": "IP has been enabled"})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to enable IP", "error": str(e)})
        
    return JsonResponse({"status":"error","message": "Failed to enable IP"})
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("ip_toggle", mode="json")
def ip_disable(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        device = fetchObject(token,WhitelistedIP.objects)
        if device:
            try:
                with transaction.atomic():
                    device.status = "inactive"
                    device.allowed_until = None
                    device.save()
                    create_log(request,None,"ip","","",device)
                    return JsonResponse({"status":"success","message": "IP has been disabled"})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to disable IP", "error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to disable IP"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("storage_add", mode="json")
def storage_get(request):
    result = None
    message = ""
    if request.method == "POST":
        requested_path = Path(request.POST.get("address", "")).resolve()
        result,context,storage,message = storage_get_helper(request,requested_path,{})
        if result == "success":
            return JsonResponse({"status": "success", "token": str(storage.token)})
        else:
            return JsonResponse({"status": "error", "message": message})
    else:
        requested_path = request.GET.get("path")
        result,context,storage,message = storage_get_helper(request,requested_path,{})
        html_modal = render_to_string("admin_panel_new_storage_modal.html",context,request)
        return JsonResponse({"html_modal":html_modal,"status":result,"message":message})
    
def storage_get_helper(request,requested_path,context):
    windows_exclude = {"windows","program files","program files (x86)","programdata","$recycle.bin","system volume information","recovery"}
    try:
        if request.method == "POST":
            if not requested_path.is_dir():
                raise Exception("You cannot save a drive. Invalid folder")
            if requested_path.parent == requested_path:
                raise Exception("You cannot save a drive. Please select a folder inside the drive")
            if requested_path.name.lower() in windows_exclude:
                raise Exception("Folder not allowed")
            if "accounting" not in requested_path.name.lower():
                raise Exception("Folder not allowed")
            if File_storage.objects.filter(address=str(requested_path)).exists():
                raise Exception("Folder already exists")
            try:
                with transaction.atomic():
                    storage = File_storage.objects.create(address=str(requested_path))
                    create_log(request,None,"storage","add","",storage)
                    return "success",{},storage,"Storage has been added"
            except Exception as e:
                raise Exception(e)
        else:
            if not requested_path or requested_path == "__drives__":
                folders = []
                for letter in string.ascii_uppercase:
                    drive = Path(f"{letter}:\\")
                    
                    if drive.exists() and drive.is_dir():
                        folders.append({
                            "name": f"{letter}:",
                            "path": str(drive)
                        })
                context = {
                    "path": "Server",
                    "parent": "",
                    "folders": folders,
                    "is_drives": True,
                }
                return "success", context, None, None

            path = Path(requested_path).resolve()
            if not path.is_dir():
                raise Exception("Folder does not exist")

            folders = []
            try:
                for p in path.iterdir():
                    if not p.is_dir():
                        continue
                    if p.name.lower() in windows_exclude:
                        continue
                    try:
                        next(p.iterdir(), None)
                        folders.append({"name": p.name,"path": str(p)})
                    except PermissionError:
                        continue
            except PermissionError:
                pass

            if path.parent == path:
                parent = "__drives__"
            else:
                parent = str(path.parent)
                
            context = {
                "path": str(path),
                "parent": parent,
                "folders": sorted(folders, key=lambda x: x["name"].lower()),
                "is_drives": False,
            }
            return "success", context, None, ""
    except Exception as e:
        return "error", context, None, str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("storage_delete", mode="json")
def storage_delete(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        result,message=storage_delete_helper(request,token)
        return JsonResponse({"status":result,"message": message}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to remove storage"})

def storage_delete_helper(request,token,postData=None):
    try:
        storage = fetchObject(token,File_storage.objects)
        if not storage:
            raise Exception("Cannot find storage")
        
        form = admin_storage_remove(storage,request.POST) if not postData else admin_storage_remove(storage,postData)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            raise Exception(error_messages)

        with transaction.atomic():
            create_log(request,None,"storage","delete","",storage)
            storage.delete()
            return "success", "Storage has been removed"
        
    except ProtectedError:
        return "error", "Storage is protected"
    except Exception as e:
        return "error", str(e)