from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils.timezone import now
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from ..models import Entity_permission,MAIN_PERMISSIONS
from .dashboard_logs import create_log
from .unified_functions_aux import updateBreadcrumbs
from .utils.decorators import rate_limit

import json

#User
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def user_view(request):
    user = request.user
    profile = user.profile
    
    if not profile:
        render(reverse("dashboard"))
        
    permit = Entity_permission.objects.filter(profile=profile, entity=None)
    permitted = set(permit.values_list("code", flat=True)) if permit else set()

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html = render_to_string("user_panel_list.html", {
            'user': user,
            'profile': profile,
            'permissions': MAIN_PERMISSIONS,
            'permitted': permitted,
            }, request=request)
        return JsonResponse({"html": html})
            
    breadcrumbs = updateBreadcrumbs(request, "User", url=reverse('user_view'))
    return render(request, 'user_panel.html', {
        'user': user,
        'profile': profile,
        'permissions': MAIN_PERMISSIONS,
        'permitted': permitted,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def user_get(request):
    user = request.user
    edit_type = request.GET.get("token")

    value = ""
    selection = ""
    if edit_type == "username":
        value = user.username
        selection = "username"
    elif edit_type == "password":
        value = ""
        selection = "password"
    elif edit_type == "fullname":
        value == user.profile.fullname 
        selection = "text"
    elif edit_type == "position":
        value == user.profile.position 
        selection = "text"
    elif edit_type == "office":
        value == user.profile.office 
        selection = "text"

    return JsonResponse({
        "value": value,
        "selection": selection
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def user_save(request):
    if request.method == 'POST':
        user = request.user
        data = json.loads(request.body)
        value = data.get('value')
        password = data.get('password')
        password_repeat = data.get('password_repeat')
        type = data.get('token')
        try:
            with transaction.atomic():
                if type == 'username':
                    if not request.user.check_password(password):
                        return JsonResponse({'status': 'error', 'message': "Incorrect password"})
                    if User.objects.filter(username=password).exclude(id=user.id).exists():
                        return JsonResponse({'status': 'error', 'message': "Username already exists"})
                    user.username = value
                    user.save()
                    
                    create_log(request,None,"profile","update","username",user.profile)
                    return JsonResponse({'status': 'success', 'message':"Username has been updated successfully"})
                elif type == 'password':
                    if value == "12345678.":
                        return JsonResponse({'status': 'error', 'message': "Password is not allowed"})
                    if value != password_repeat:
                        return JsonResponse({'status': 'error', 'message': "New passwords do  not match"})
                    if not request.user.check_password(password):
                        return JsonResponse({'status': 'error', 'message': "Old password is incorrect"})
                    user.profile.password_changed = True
                    user.set_password(value)
                    user.save()
                    create_log(request,None,"profile","update","password",user.profile)
                    update_session_auth_hash(request, user)
                    return JsonResponse({'status': 'success', 'message':"Password updated, Please relog"})
                elif type == 'fullname':
                    log = create_log(request,None,"profile","update","fullname",user.profile)
                    user.profile.fullname = value
                    user.profile.save()
                    create_log(request,None,"profile","update","fullname",user.profile,log)
                    return JsonResponse({'status': 'success', 'message':"Name has been updated successfully"})
                elif type == 'position':
                    log = create_log(request,None,"profile","update","position",user.profile)
                    user.profile.position = value
                    user.profile.save()
                    create_log(request,None,"profile","update","position",user.profile,log)
                    return JsonResponse({'status': 'success', 'message':"Position has been updated successfully"})
                elif type == 'office':
                    log = create_log(request,None,"profile","update","office",user.profile)
                    user.profile.office = value
                    user.profile.save()
                    create_log(request,None,"profile","update","office",user.profile,log)
                return JsonResponse({'status': 'success', 'message':"Office has been updated successfully"})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': "Failed to modify user settings","error":str(e)})    
    else:
        return JsonResponse({'status': 'error', 'message': "Failed to modify user settings"})       
    