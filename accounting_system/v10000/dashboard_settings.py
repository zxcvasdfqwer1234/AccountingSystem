from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.timezone import now
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from django.template.loader import render_to_string
from .forms_settings import settings_update
from .dashboard_logs import create_log
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity
from .unified_functions_main import getList
from .utils.decorators import perm_required,rate_limit
import json

TYPE_LABELS = {
    "setup": "Setup",
    "application": "Application",
    "info": "Information",
}

@login_required
@rate_limit("ALL", "60/m")
@perm_required("settings_view")
def settings_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    settings_list = settings_helper(request,entity)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("settings_panel_list.html", {'settings_list': settings_list}, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Settings", url=reverse('settings_view'))
    return render(request, 'settings_panel.html', {
        'settings_list': settings_list,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def settings_helper(request,entity):
    settings_list = {}
    for s in entity.settings.all().exclude(settings_type__in=["journal","special","control","report","config"]):
        label = TYPE_LABELS.get(s.settings_type.lower(), s.settings_type.title())
        settings_list.setdefault(label, []).append(s)
    return settings_list

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def settings_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    token = request.GET.get("token")
    settings = fetchObject(token,entity.settings)

    return JsonResponse({
        "value": settings.settings_value,
        "selection":  settings.settings_selection,
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("settings_edit")
def settings_save(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        data = json.loads(request.body)
        token = data.get("token")
        result, settings, message = settings_save_helper(request,entity,token,data)
        return JsonResponse({'status': result, 'message': message})
    return JsonResponse({"status":"error","message": "Failed to save settings"})

def settings_save_helper(request,entity,token,data):
    try:
        settings = fetchObject(token,entity.settings)
        if not settings:
            raise Exception("Settings not found")
        
        form = settings_update(data, settings_obj=settings, entity=entity)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            raise Exception(error_messages)
        with transaction.atomic():
            log = create_log(request,entity,"settings","update","",settings)
            settings.settings_value = form.cleaned_data["value"]
            create_log(request,entity,"settings","update","",settings,log)
            settings.save()
            return "success", settings, f"{settings.settings_name} has been updated"
    except Exception as e:
        return "error",None,str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("settings_edit")
def settings_report(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["specials","accounts","banks","taxes"])

    if request.method == "POST":
        data = json.loads(request.body)
        token = data.get("token")

        if request.method == "POST":
            settings = fetchObject(token,entity.settings)
            try:
                with transaction.atomic():
                    if settings:
                        account_js = data.get("account")
                        account = fetchObject(account_js,entity.accounts)
                        settings.settings_value = account.token if account else ""
                        settings.save()
                        settings.account_type = account.account_type if account else ""
                        setting_special = entity.settings.filter(settings_id__contains=f"{settings.settings_id}_s",settings_type="special").first()
                        if setting_special:
                            special_js = data.get("special")
                            special = fetchObject(special_js,entity.specials)
                            setting_special.settings_value = special.token if special else ""
                            setting_special.save()
                        setting_control = entity.settings.filter(settings_id__contains=f"{settings.settings_id}_c",settings_type="control").first()
                        if setting_control:
                            if account:
                                control_js = data.get("control")
                                if account.account_type == "bank":
                                    control = fetchObject(control_js,entity)
                                    setting_control.settings_value = f"banks|{control.token}" if control else ""
                                elif account.account_type == "tax":
                                    control = fetchObject(control_js,entity)
                                    setting_control.settings_value = f"taxes|{control.token}" if control else ""
                                else:
                                    setting_control.settings_value = ""
                                setting_control.save()

                        
                        settings_list = entity.settings.filter(settings_type="journal").order_by("settings_name")
                        for s in settings_list:
                            controls = None
                            s.special = entity.settings.filter(settings_id__contains=f"{s.settings_id}_s",settings_type="special").first()
                            s.control = entity.settings.filter(settings_id__contains=f"{s.settings_id}_c",settings_type="control").first()
                            s.mode = "view"

                            account = fetchObject(s.settings_value,entity.accounts)
                            if account:
                                if account.account_type == "bank":
                                    controls = banks
                                    for i in controls:
                                        i.control_token = f"banks|{i.token}"
                                        i.control_code = i.bank_code
                                        i.control_name = i.bank_name
                                elif account.account_type == "tax":
                                    controls = taxes
                                    for i in controls:
                                        i.control_token = f"taxes|{i.token}"
                                        i.control_code = i.tax_code
                                        i.control_name = i.tax_name
                            s.controls = controls

                        html_body = render_to_string("transaction_panel_report_list.html", {"settings": settings_list, "accounts": accounts, "specials": specials}, request=request)
                        return JsonResponse({'html_body': html_body, 'status': 'success', 'message': f"{settings.settings_name} has been updated"})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to save settings", "error": str(e)})
        return JsonResponse({"status":"error","message": "Failed to save settings"})
    
    settings_list = entity.settings.filter(settings_type="journal").order_by("settings_name")
    token = request.GET.get("token")
    settings = fetchObject(token,entity.settings)
    for s in settings_list:
        controls = None
        s.special = entity.settings.filter(settings_id__contains=f"{s.settings_id}_s",settings_type="special").first()
        s.control = entity.settings.filter(settings_id__contains=f"{s.settings_id}_c",settings_type="control").first()
        s.mode = "view"
        if settings:
            if settings.token == s.token:
                s.mode = "edit"

        account = fetchObject(s.settings_value,entity.accounts)
        if account:
            if account.account_type == "bank":
                controls = banks
                for i in controls:
                    i.control_token = f"banks|{i.token}"
                    i.control_code = i.bank_code
                    i.control_name = i.bank_name
            elif account.account_type == "tax":
                controls = taxes
                for i in controls:
                    i.control_token = f"taxes|{i.token}"
                    i.control_code = i.tax_code
                    i.control_name = i.tax_name
        s.controls = controls

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("transaction_panel_report_list.html", {"settings": settings_list, "accounts": accounts, "specials": specials}, request=request)
        return JsonResponse({"html_body": html_body})
    
    return render(request, "transaction_panel_report.html", {"settings": settings_list, "accounts": accounts, "specials": specials})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("settings_view")
def settings_report_control(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["banks","taxes"])

    token = request.GET.get("token")

    control = fetchObject(token,entity.accounts,"account_type")
    if control == "bank":
        controls = [
            {
                "token": f"banks|{i.token}",
                "label": f"{i.bank_code} - {i.bank_name}"
            }
            for i in banks
        ]
    elif control == "tax":
        controls = [
            {
                "token": f"taxes|{i.token}",
                "label": f"{i.tax_code} - {i.tax_name}"
            }
            for i in taxes
        ]
    else:
        controls = []

    return JsonResponse({"control": control, "controls": controls})