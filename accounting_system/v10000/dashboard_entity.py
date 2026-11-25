from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from .forms_entity import form_entity_add,form_entity_remove
from .dashboard_logs import create_log
from ..models import User,Entity,Entity_permission,Profile,ENTITY_PERMISSIONS
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getPermittedEntities
from .utils.decorators import perm_required,rate_limit

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("main_view")
def entity_view(request):
    entities = getPermittedEntities(request)
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("entity_panel_list.html", {'user': request.user,'profile': request.user.profile,'entities': entities}, request=request)
        return JsonResponse({"html_body": html_body})

    breadcrumbs = updateBreadcrumbs(request, "Entities", url=reverse('entity_view'))
    return render(request, 'entity_panel.html', {
        'user': request.user,
        'profile': request.user.profile,
        'entities': entities,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def entity_run(request):
    token = request.POST.get("token")
    entity = fetchObject(token,Entity.objects)
    p_checked = permCheck(request, "entity_view", mode="json", entity=str(entity.token))
    if p_checked is not True:
        return p_checked
    if entity:
        try:
            create_log(request,None,"entity","run","",entity)
            request.session["entity_token"] = str(entity.token)
            return JsonResponse({"status":"success","message": "Entered entity successfully","reload":"reload"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to enter entity","reload":"reload","error":str(e)})
    else:
        return JsonResponse({"status":"error","message": "Failed to enter entity","reload":"reload"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def entity_save(request):
    result = None
    message = ""
    if request.method == "POST":
        form = form_entity_add(request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        data = form.mapped_data
        try:
            with transaction.atomic():
                name = data["name"]
                
                token = request.POST.get("token")
                entity = fetchObject(token,Entity.objects)
                if entity:
                    p_checked = permCheck(request, "main_edit", mode="json")
                    if p_checked is not True:
                        return p_checked
                    exists = Entity.objects.filter(name=name).exclude(pk=entity.pk).first()
                    if exists:
                        raise Exception("Name already exists")
                    log = create_log(request,None,"entity","rename","",entity)
                    entity.name = name
                    entity.save()
                    create_log(request,None,"entity","rename","",entity,log)
                else:
                    p_checked = permCheck(request, "main_add", mode="json")
                    if p_checked is not True:
                        return p_checked
                    exists = Entity.objects.filter(name=name).first()
                    if exists:
                        raise Exception("Name already exists")
                    entity = Entity.objects.create(name = name)

                    creator = request.user.profile
                    Entity_permission.objects.bulk_create([
                        Entity_permission(
                            entity=entity,
                            profile=creator,
                            code=item["type"]
                        )
                        for item in ENTITY_PERMISSIONS
                    ])
                    create_log(request,None,"entity","add","",entity)
                message = f"{name} has been saved"
                result = "success"

                token = entity.token
                modal = "Update"
                mode = "view"
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to save","error": str(e)})
    else:
        token = request.GET.get("token")
        entity = fetchObject(token,Entity.objects)
        if entity:
            modal = "Update"
            mode = request.GET.get("mode")
        else:
            modal = "Add Entity"
            mode = "add"

    context = {
        "modal_title": modal,
        "mode": mode,
        "entity": entity,
        "token": token,
    }
    html_modal = render_to_string("entity_panel_new_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("main_permission",mode="json")
def entity_get(request):
    result = None
    message = ""
    if request.method == "POST":
        token = request.POST.get("token")
        entity = fetchObject(token,Entity.objects)
        user = request.POST.get("user")
        profile = fetchObject(user,Profile.objects)
        result,message=entity_get_helper(request,profile,entity)
        if result == "success":
            message = "Modified entity permissions successfully"
            result = "success"
            mode = "view"
    else:   
        token = request.GET.get("token")
        mode = request.GET.get("mode")
        user = request.GET.get("user")
        entity = fetchObject(token,Entity.objects)
        profile = fetchObject(user,Profile.objects)

    all_users = User.objects.exclude(id__in=[request.user.id, request.user.profile.created_by_id])
    permitted = set()
    if profile and entity:
        permit = Entity_permission.objects.filter(profile=profile, entity=entity)
        permitted = set(permit.values_list("code", flat=True)) if permit else set()
        html_permission = render_to_string("entity_panel_users_lists.html", {'permissions': ENTITY_PERMISSIONS,'permitted': permitted, "mode": mode}, request=request)
        html_permission_btn = render_to_string("entity_panel_users_btns.html", {"token": token,"user": user, "mode": mode}, request=request)
        return JsonResponse({"html_permission": html_permission, "html_permission_btn": html_permission_btn,"status":result,"message":message})
    
    context = {
        "entity_name": entity.name,
        "permissions": ENTITY_PERMISSIONS,
        "permitted": permitted,
        "all_users": all_users,
        "token": token,
        "user": user,
        "mode": mode,
    }
    html_modal = render_to_string("entity_panel_users_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

def entity_get_helper(request,profile,entity,postData=None):
    try:
        with transaction.atomic():
                permissions = request.POST.getlist("permissions") if not postData else postData.getlist("permissions")
                valid_permissions = [item["type"] for item in ENTITY_PERMISSIONS]
                if not (profile and entity):
                    raise Exception("An invalid user or entity has been detected. Changes not saved")
                for code in permissions:
                    if not code in valid_permissions:
                        print(code)
                        raise Exception("An invalid permission has been detected. Changes not saved")
                    
                Entity_permission.objects.filter(entity=entity,profile=profile).exclude(code__in=permissions).delete()
                existing_codes = set(Entity_permission.objects.filter(entity=entity, profile=profile).values_list("code", flat=True))
                for code in permissions:
                    if code not in existing_codes:
                        Entity_permission.objects.create(
                            entity=entity,
                            profile=profile,
                            code=code
                        )
        return "success","Modified entity permissions successfully"
    except Exception as e:
        return "error",str(e)
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("main_delete",mode="json")
def entity_delete(request):
    if request.method == 'POST':
        token = request.POST.get("token")
        entity = fetchObject(token,Entity.objects)
        form = form_entity_remove(request.user, entity, request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        try:
            with transaction.atomic():
                create_log(request,None,"entity","delete","",entity)
                entity.delete()
                return JsonResponse({"status":"success","message": "Entity has been removed"})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove entity","error": "Entity is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove entity","error":str(e)})
    return JsonResponse({"status":"error","message": "Failed to remove entity"})