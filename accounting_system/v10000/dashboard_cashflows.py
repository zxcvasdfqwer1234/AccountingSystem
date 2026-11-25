from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from .forms_cashflows_unified import chart_cashflow_add, chart_cashflow_remove
from .dashboard_logs import create_log
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,safeGet
from .utils.decorators import perm_required,rate_limit
import json

@login_required
@csrf_protect
@rate_limit("ALL", "60/m")
@perm_required("cashflow_view")
def cashflow_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    chart_list = chart(request,entity)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("cashflow_panel_list.html", {"chart_list": chart_list}, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Cash Flows", url=reverse('cashflow_view'))
    return render(request, 'cashflow_panel.html', {
        'chart_list': chart_list,
        'breadcrumbs': breadcrumbs,
        'year': now().year,
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("cashflow_add", mode="json")
def cashflow_multi(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode("utf-8"))
            rows = data.get("rows", [])
            errors = []
            for idx, row in enumerate(rows):
                logger = {
                    "row": idx,
                    "status": "failed",
                    "message": "",
                }
                try:
                    with transaction.atomic():
                        cashflow_form_group = safeGet(row, 0).strip()
                        if not cashflow_form_group:
                            raise Exception("Missing cash flow group")

                        cashflow_code = safeGet(row, 1).strip()
                        exists = entity.cashflows.filter(cashflow_code=cashflow_code).exists()
                        if exists:
                            raise Exception("Duplicate cash flow code")

                        cashflow_name = safeGet(row, 2).strip()
                        if not cashflow_name:
                            raise Exception("Cash flow name is missing")
                        
                        cashflow_class = ""
                        cashflow_class_sub = ""
                        if cashflow_form_group == "operating_inflow":
                            cashflow_class = "operating"
                            cashflow_class_sub = "inflow"
                        elif cashflow_form_group == "operating_outflow":
                            cashflow_class = "operating"
                            cashflow_class_sub = "outflow"
                        elif cashflow_form_group == "investing_inflow":
                            cashflow_class = "investing"
                            cashflow_class_sub = "inflow"
                        elif cashflow_form_group == "investing_outflow":
                            cashflow_class = "investing"
                            cashflow_class_sub = "outflow"
                        elif cashflow_form_group == "financing_inflow":
                            cashflow_class = "financing"
                            cashflow_class_sub = "inflow"
                        elif cashflow_form_group == "financing_outflow":
                            cashflow_class = "financing"
                            cashflow_class_sub = "outflow"
                        else:
                            raise Exception("Cash flow class is missing") 
                                        
                        cashflow = entity.cashflows.create(
                            cashflow_class = cashflow_class,
                            cashflow_class_sub = cashflow_class_sub,
                            cashflow_code = cashflow_code,
                            cashflow_name = cashflow_name,
                            cashflow_status = "",
                            entity_id = request.entity.token
                        )
                        create_log(request,entity,"cashflows","add","",cashflow)
                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": "Succeedded in importing but may not include invalid cash flows","error":errors})
            else:
                return JsonResponse({"status": "success", "message": "Succeedded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to import cash flows","error": str(e)})
    return JsonResponse({"status": "error", "message": "Failed to import cash flows"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def cashflow_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    if request.method == "POST":
        form = chart_cashflow_add(request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        
        data = form.mapped_data
        result,cashflow,message = cashflow_save_helper(request,entity,data)
        if result == "success":
            modal = f"Update {cashflow.cashflow_name}"
            mode = "view"
            token = cashflow.token
            cashflow_class = makeToken(request,"string_" + cashflow.cashflow_class + "_" + cashflow.cashflow_class_sub)
        else:
            return JsonResponse({"status": result, "message": "Failed to save cash flow","error": message})
    else:
        token = request.GET.get("token")
        cashflow, existed = cashflow_check_data(request, entity, token)
        if cashflow:
            modal = f"Update {cashflow.cashflow_name}"
            mode = request.GET.get("mode")
            cashflow_class = makeToken(request,"string_" + cashflow.cashflow_class + "_" + cashflow.cashflow_class_sub)
        else:
            modal = "Add Cash Flow"
            mode = "add"
            cashflow_class = ""
    
    groups = group_list(request,entity)
    context = {
        "modal_title": modal,
        "mode": mode,
        "cashflow_class": cashflow_class,
        "token": token,
        "cashflow": cashflow,
        "groups": groups
    }
    html_modal = render_to_string("cashflow_panel_new_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

def cashflow_save_helper(request,entity,data):
    try:
        with transaction.atomic():
            cashflow_code = data["cashflow_code"]
            cashflow_name = data["cashflow_name"]
            cashflow_form_group = readToken(request,request.POST.get("group"))

            if cashflow_form_group == "string_operating_inflow":
                cashflow_class = "operating"
                cashflow_class_sub = "inflow"
            elif cashflow_form_group == "string_operating_outflow":
                cashflow_class = "operating"
                cashflow_class_sub = "outflow"
            elif cashflow_form_group == "string_investing_inflow":
                cashflow_class = "investing"
                cashflow_class_sub = "inflow"
            elif cashflow_form_group == "string_investing_outflow":
                cashflow_class = "investing"
                cashflow_class_sub = "outflow"
            elif cashflow_form_group == "string_financing_inflow":
                cashflow_class = "financing"
                cashflow_class_sub = "inflow"
            elif cashflow_form_group == "string_financing_outflow":
                cashflow_class = "financing"
                cashflow_class_sub = "outflow"
            else:
                cashflow_class = None
                cashflow_class_sub = None
            
            if not (cashflow_code and cashflow_name and cashflow_class and cashflow_class_sub):
                raise Exception("Missing required fields")
            
            token = request.POST.get("token")
            cashflow = fetchObject(token,entity.cashflows)
            if cashflow:
                p_checked = permCheck(request, "cashflow_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.cashflows.filter(cashflow_code=cashflow_code).exclude(pk=cashflow.pk).exists()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"cashflows","update","",cashflow)
                cashflow.cashflow_class = cashflow_class
                cashflow.cashflow_class_sub = cashflow_class_sub
                cashflow.cashflow_code = cashflow_code
                cashflow.cashflow_name = cashflow_name
                cashflow.save()
                create_log(request,entity,"cashflows","update","",cashflow,log)
            else:
                p_checked = permCheck(request, "cashflow_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.cashflows.filter(cashflow_code=cashflow_code).exists()
                if exists:
                    raise Exception("Code already exists")
                cashflow = entity.cashflows.create(
                    cashflow_class = cashflow_class,
                    cashflow_class_sub = cashflow_class_sub,
                    cashflow_code = cashflow_code,
                    cashflow_name = cashflow_name,
                    cashflow_status = "",
                    entity_id = request.entity.token
                )
                create_log(request,entity,"cashflows","add","",cashflow)

            return "success", cashflow, f"{cashflow_name} has been saved"
    except Exception as e:
        return "error", None, str(e)            
   
def cashflow_check_data(request, entity, token):    
    cashflow = fetchObject(token,entity.cashflows)
    existed = False

    if cashflow:
        entry_count = entity.entries.filter(entry_cashflow_id=cashflow.pk).exists()
        account_count = entity.accounts.filter(account_cashflow_id=cashflow.pk).exists()

        if entry_count or account_count:
            existed = True

    return cashflow,existed

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("cashflow_delete", mode="json")
def cashflow_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':
        token = request.POST.get("token")
        cashflow, existed = cashflow_check_data(request, entity, token)
        form = chart_cashflow_remove(cashflow,request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        try:
            with transaction.atomic():
                if existed:
                    return JsonResponse({"status":"error","message": "Cash flow is being referenced"})
                else:
                    create_log(request,entity,"cashflows","delete","",cashflow)
                    cashflow.delete()
                    return JsonResponse({"status":"success","message": "Cash flow has been removed"})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove cash flow","error": "Cash Flow is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove cash flow","error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to remove cash flow"})

@csrf_protect
@login_required
@rate_limit("ALL", "200/m")
def cashflow_code(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    token = request.GET.get("token")
    code = request.GET.get("code")
    
    cashflow = fetchObject(token,entity.cashflows)
    if cashflow:
        exists = entity.cashflows.filter(cashflow_code=code).exclude(pk=cashflow.pk).exists()
    else:
        exists = entity.cashflows.filter(cashflow_code=code).exists()

    return JsonResponse({"status": "error" if exists else "success"})
    
def group_list(request,entity):
    string_operating = getattr(entity.settings.filter(settings_id="string_operating").first(),"settings_value","Operating Cash Flow")
    string_investing = getattr(entity.settings.filter(settings_id="string_investing").first(),"settings_value","Investing Cash Flow")
    string_financing = getattr(entity.settings.filter(settings_id="string_financing").first(),"settings_value","Financing Cash Flow")

    MAIN_GROUPS = {
        "string_operating_inflow": string_operating + "  - Inflow",
        "string_operating_outflow": string_operating + " - Outflow",
        "string_investing_inflow": string_investing + " - Inflow",
        "string_investing_outflow": string_investing + " - Outflow",
        "string_financing_inflow": string_financing + " - Inflow",
        "string_financing_outflow": string_financing + " - Outflow",
    }

    groups = []

    for key, label in MAIN_GROUPS.items():
        groups.append({
            "token": makeToken(request,key),
            "label": label    
        })

    return groups

def chart(request,entity):
    chart_list = []
    string_operating = getattr(entity.settings.filter(settings_id="string_operating").first(),"settings_value","Operating Cash Flow")
    string_investing = getattr(entity.settings.filter(settings_id="string_investing").first(),"settings_value","Investing Cash Flow")
    string_financing = getattr(entity.settings.filter(settings_id="string_financing").first(),"settings_value","Financing Cash Flow")

    chart_list.append((string_operating,""))
    operating_inflow = entity.cashflows.filter(cashflow_class="operating",cashflow_class_sub="inflow").order_by("cashflow_code","cashflow_name")
    chart_list.append(("Inflow",operating_inflow))
    operating_outflow = entity.cashflows.filter(cashflow_class="operating",cashflow_class_sub="outflow").order_by("cashflow_code","cashflow_name")
    chart_list.append(("Outflow",operating_outflow))

    chart_list.append((string_investing,""))
    investing_inflow = entity.cashflows.filter(cashflow_class="investing",cashflow_class_sub="inflow").order_by("cashflow_code","cashflow_name")
    chart_list.append(("Inflow",investing_inflow))
    investing_outflow = entity.cashflows.filter(cashflow_class="investing",cashflow_class_sub="outflow").order_by("cashflow_code","cashflow_name")
    chart_list.append(("Outflow",investing_outflow))
    
    chart_list.append((string_financing,""))
    financing_inflow = entity.cashflows.filter(cashflow_class="financing",cashflow_class_sub="inflow").order_by("cashflow_code","cashflow_name")
    chart_list.append(("Inflow",financing_inflow))
    financing_outflow = entity.cashflows.filter(cashflow_class="financing",cashflow_class_sub="outflow").order_by("cashflow_code","cashflow_name")
    chart_list.append(("Outflow",financing_outflow))

    return chart_list