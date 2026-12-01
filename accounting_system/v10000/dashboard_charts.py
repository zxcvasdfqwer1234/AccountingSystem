from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse,JsonResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from .journal_engine import AccountEntry,DeleteEntry
from .forms_charts_unified import chart_account_add,chart_account_remove,chart_group_add,chart_group_remove,chart_sub_account_add,chart_sub_account_remove
from .dashboard_logs import create_log
from .static_others import ACCOUNT_TYPE_ASSET, ACCOUNT_TYPE_LIABILITY, ACCOUNT_TYPE_EQUITY, ACCOUNT_TYPE_PL, ACCOUNT_CATEGORY_FP, ACCOUNT_CATEGORY_PL
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getFundLabel,getJournalLabel
from .unified_functions_main import getListGroups,getListCashflows,getListAccounts
from .utils.decorators import perm_required,rate_limit
import json

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("chart_view")
def chart_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    chart_list = chart(request,entity)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("chart_panel_list.html", {"chart_list": chart_list}, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Chart of Accounts", url=reverse('chart_view'))
    return render(request, "chart_panel.html", {
        "chart_list": chart_list,
        "breadcrumbs": breadcrumbs,
        "year": now().year, 
        })

#GROUPS
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("group_add", mode="json")
def group_multi(request):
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
                        group_code = safe_get(row, 2).strip()
                        group_name = safe_get(row, 3).strip()
                        group_form_group = safe_get(row, 0).strip()
                        group_form_group_sub = safe_get(row, 1).strip()
                        
                        if not group_code:
                            raise Exception("Missing group code")
                    
                        if not group_name:
                            raise Exception("Missing group name")

                        group_class,group_class_sub,group_balance,group_nominal,error = group_helper(group,group_form_group,group_form_group_sub)

                        if error:
                            raise Exception(error)

                        exists = entity.groups.filter(group_code=group_code).first()
                        if exists:
                            raise Exception("Duplicate group code")

                        group = entity.groups.create(
                            group_class = group_class,
                            group_class_sub = group_class_sub,
                            group_code = group_code,
                            group_name = group_name,
                            group_balance = group_balance,
                            group_nominal = group_nominal,
                            entity_id = request.entity.token
                        )
                        create_log(request,entity,"groups","add","",group)
                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": "Succeeded in importing but may not include invalid groups","error":errors})
            else:
                return JsonResponse({"status": "success", "message": "Succeedded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to import groups", "error":str(e)})
    return JsonResponse({"status": "error", "message": "Failed to import groups"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def group_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    if request.method == "POST":
        form = chart_group_add(request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        
        data = form.mapped_data
        result,group,message = group_save_helper(request,entity,data)
        if result == "success":
            modal = f"Update {group.group_name}"
            mode = "view"
            token = group.token
            group_class = makeToken(request,group.group_class)
            group_class_sub = makeToken(request,group.group_class_sub) if group.group_class_sub else None
            cat_list,category = group_type_list(request,group.group_class)
            x, existed = group_check_data(request, entity, token)
            exist = existed
        else:
            return JsonResponse({"status": result, "message": "Failed to save account group","error": message})
    else:
        token = request.GET.get("token")
        group, existed = group_check_data(request, entity, token)
        if group:
            modal = f"Update {group.group_name}"
            mode = request.GET.get("mode")
            group_class = makeToken(request,group.group_class)
            group_class_sub = makeToken(request,group.group_class_sub) if group.group_class_sub else None
            cat_list,category = group_type_list(request,group.group_class)
            exist = existed
        else:
            modal = "Add group"
            mode = "add"
            group_class = ""
            group_class_sub = ""
            cat_list = []
            category = False
            exist = False

    groups = group_list(request,entity)
    context = {
        "modal_title": modal,
        "mode": mode,
        "group_class": group_class,
        "group_class_sub": group_class_sub,
        "sub_class": category,
        "cat_list": cat_list,
        "token": token,
        "group": group,
        "groups":groups,
        "exist": exist
    }
    html_modal = render_to_string("chart_panel_new_group_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

def group_save_helper(request,entity,data):
    try:
        with transaction.atomic():
            group_code = data["group_code"]
            group_name = data["group_name"]
            group_form_group = readToken(request,request.POST.get("group")) if request.POST.get("group") else None
            group_form_group_sub = readToken(request,request.POST.get("group_sub")) if request.POST.get("group_sub") else None
            
            token = request.POST.get("token")
            group, existed = group_check_data(request, entity, token)

            if group and existed:
                group_form_group = group.group_class

            if not group_code:
                raise Exception("Missing required fields (GROUP CODE)")
            
            if not group_name:
                raise Exception("Missing required fields (GROUP NAME)")

            group_class,group_class_sub,group_balance,group_nominal,error = group_helper(group,group_form_group,group_form_group_sub)
            
            if error:
                raise Exception(error)
                                                
            if group:
                p_checked = permCheck(request, "group_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.groups.filter(group_code=group_code).exclude(pk=group.pk).exists()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"groups","update","",group)

                contra_types = ["contra", "contra_dep", "contra_imp", "contra_ada"]

                group.group_class = group_class
                group.group_class_sub = group_class_sub
                group.group_code = group_code
                group.group_name = group_name
                group.group_balance = group_balance
                group.group_nominal = group_nominal
                group.save()

                update_fields = {
                    "account_class": group_class,
                    "account_class_sub": group_class_sub,
                    "account_balance": group_balance,
                }
                                
                if group_class != "equity":
                    update_fields["account_nominal"] = group_nominal

                group.accounts.exclude(account_type__in=contra_types).update(**update_fields)
                
                group.accounts.filter(account_type__in=contra_types).update(
                    account_class=group_class,
                    account_class_sub=group_class_sub,
                    account_balance="credit" if group_balance == "debit" else "debit",
                    account_nominal=group_nominal,
                )

                create_log(request,entity,"groups","update","",group,log)
            else:
                p_checked = permCheck(request, "group_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.groups.filter(group_code=group_code).first()
                if exists:
                    raise Exception("Code already exists")
                group = entity.groups.create(
                    group_class = group_class,
                    group_class_sub = group_class_sub,
                    group_code = group_code,
                    group_name = group_name,
                    group_balance = group_balance,
                    group_nominal = group_nominal,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"groups","add","",group)
            return "success", group, f"{group_name} has been saved"
    except Exception as e:
        return "error", None, str(e)
  
def group_helper(group,group_form_group,group_form_group_sub):
    valid_category = None
    group_class = group_form_group
    group_class_sub = group_form_group_sub
    try:
        if group_class == "asset":
            valid_category = [item["type"] for item in ACCOUNT_CATEGORY_FP]
            group_balance = "debit"
            group_nominal = "permanent"
        elif group_class == "liability":
            valid_category = [item["type"] for item in ACCOUNT_CATEGORY_FP]
            group_balance = "credit"
            group_nominal = "permanent"
        elif group_class == "equity":
            group_balance = "credit"
            group_nominal = "permanent"
        elif group_class == "pl":
            valid_category = [item["type"] for item in ACCOUNT_CATEGORY_PL]
            group_balance = "credit" if group_class_sub == "income" else "debit"
            group_nominal = "nominal"
        elif group_class == "oci":
            group_balance = "credit"
            group_nominal = "nominal"
            
        if not group_class:
            raise Exception("Missing required fields (GROUP)")

        if group_class in ["asset","liability","pl"]:
            if group_class in ["asset","liability"]:
                if not group_class_sub:
                    group_class_sub = "auto"
                if not group_class_sub in valid_category:
                    raise Exception("Missing required fields (SUB GROUP)")
                if group:
                    if group.accounts.filter(account_type__in=["cash","petty","bank"]).exists():
                        if group_class_sub == "noncurrent":
                            raise Exception("Sub group cannot be non current only")
                    if group.accounts.filter(account_type__in=["subsidiary","inventory","tax"]).exists():
                        if group_class_sub in ["current","noncurrent"]:
                            raise Exception("Sub group cannot be current or non current only")
                    if group.accounts.filter(account_type__in=["property_inv","property","bio","intangible","others","progress"]).exists():
                        if group_class_sub == "current":
                            raise Exception("Sub group cannot be current only")
            if group_class == "pl":
                if not group_class_sub in valid_category:
                    raise Exception("Missing required fields (SUB GROUP)")
            
        if not group_balance:
            raise Exception("Missing required fields (GROUP)")
        
        if not group_nominal:
            raise Exception("Missing required fields (GROUP)")

        return group_class,group_class_sub,group_balance,group_nominal, ""
    except Exception as e:
        return None,None,None,None,e

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("group_delete", mode="json")
def group_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == "POST":
        token = request.POST.get("token")
        group, existed = group_check_data(request, entity, token)
        form = chart_group_remove(group,request.POST)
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
                    return JsonResponse({"status":"error","message": "Group is being referenced"})
                else:
                    create_log(request,entity,"groups","delete","",group)
                    group.delete()
                    return JsonResponse({"status":"success","message": "Group has been removed"})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove group","error": "Group is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove group","error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to remove group","reload":""})

@csrf_protect
@login_required
@rate_limit("ALL", "200/m")
def group_cat(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    token = request.GET.get("token")
    type_id = readToken(request,token) if token else None
    cat_list,category = group_type_list(request,type_id)

    html = render_to_string("chart_panel_new_account_type_modal.html", {
        "type": token,
        "group_class": True,
        "category": category,
        "cat_list": cat_list,
    })

    return HttpResponse(html)

@csrf_protect
@login_required
@rate_limit("ALL", "200/m")
def group_code(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    token = request.GET.get("token")
    code = request.GET.get("code")
    
    group = fetchObject(token,entity.groups)
    if group:
        exists = entity.groups.filter(group_code=code).exclude(pk=group.pk).exists()
    else:
        exists = entity.groups.filter(group_code=code).exists()

    return JsonResponse({"status": "error" if exists else "success"})

def group_check_data(request,entity,token):
    group = fetchObject(token,entity.groups)

    existed = entity.accounts.filter(account_group_id=group.pk).exists() if group else False
    return group, existed

def group_type_list(request,type_id):
    cat_list = []
    category = False
    if type_id == "asset":
        category = True
        cat_list = ACCOUNT_CATEGORY_FP
        for c in cat_list:
            c["token"] = makeToken(request,c["type"])
    elif type_id == "liability":
        category = True
        cat_list = ACCOUNT_CATEGORY_FP
        for c in cat_list:
            c["token"] = makeToken(request,c["type"])
    elif type_id == "equity":
        pass
    elif type_id == "pl":
        category = True
        cat_list =  ACCOUNT_CATEGORY_PL
        for c in cat_list:
            c["token"] = makeToken(request,c["type"])
    elif type_id == "oci":
        None
    return cat_list,category

def group_list(request,entity):
    settings_oci_enabled = getattr(entity.settings.filter(settings_id="settings_oci_enabled").first(),"settings_value","false")

    string_asset = getattr(entity.settings.filter(settings_id="string_asset").first(),"settings_value","Assets")
    string_liability = getattr(entity.settings.filter(settings_id="string_liability").first(),"settings_value","Liabilities")
    string_equity = getattr(entity.settings.filter(settings_id="string_equity").first(),"settings_value","Equity")
    string_pl = getattr(entity.settings.filter(settings_id="string_pl").first(),"settings_value","Revenue")
    string_oci = getattr(entity.settings.filter(settings_id="string_oci").first(),"settings_value","Other Comprehensive Income")
    
    if settings_oci_enabled == "true":
        MAIN_GROUPS = {
            "asset": string_asset,
            "liability": string_liability,
            "equity": string_equity,
            "pl": string_pl,
            "oci": string_oci,
        }
    else:
        MAIN_GROUPS = {
            "asset": string_asset,
            "liability": string_liability,
            "equity": string_equity,
            "pl": string_pl,
        }

    groups = []

    for key, label in MAIN_GROUPS.items():
        groups.append({
            "token": makeToken(request,key),
            "label": label    
        })

    return groups

#ACCOUNTS
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("account_add", mode="json")
def account_multi(request):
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
                        account_code = safe_get(row, 2).strip()
                        account_code_alt = safe_get(row, 3).strip()
                        account_name = safe_get(row, 4).strip()
                        account_description = safe_get(row, 5).strip()
                        account_form_group= safe_get(row, 1).strip()
                        account_form_parent = safe_get(row, 7).strip()
                        account_form_type = safe_get(row, 6).strip()
                        account_form_cashflow = safe_get(row, 8).strip()
                        main_group = safe_get(row,0).strip()

                        group = entity.groups.filter(group_code=account_form_group).first()
                        account_cashflow = entity.cashflows.filter(cashflow_code=account_form_cashflow).first()

                        if not group:
                            raise Exception("Missing group")

                        if group.group_class != main_group:
                            raise Exception("Missing group")

                        if not account_code:
                            raise Exception("Missing account code")
                    
                        if not account_name:
                            raise Exception("Missing account name")
                        
                        account_class,account_class_sub,account_type,account_balance,account_nominal,account_parent,error = account_helper(request,entity,group,account_form_type,account_form_parent,None,True)

                        if error:
                            raise Exception(error)

                        exists = entity.accounts.filter(account_code=account_code).first()
                        if exists:
                            raise Exception("Duplicate account code")

                        account = entity.accounts.create(
                            account_group = group,
                            account_class = account_class,
                            account_class_sub = account_class_sub,
                            account_code = account_code,
                            account_code_alt = account_code_alt,
                            account_name = account_name,
                            account_description = account_description,
                            account_type = account_type,
                            account_balance = account_balance,
                            account_nominal = account_nominal,
                            account_parent = account_parent,
                            account_cashflow = account_cashflow,
                            entity_id = request.entity.token
                        )
                        create_log(request,entity,"accounts","add","",account)
                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": "Succeedded in importing but may not include invalid accounts","error":errors})
            else:
                return JsonResponse({"status": "success", "message": "Succeedded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to import accounts","error":str(e)})
    return JsonResponse({"status": "error", "message": "Failed to import accounts"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def account_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    if request.method == "POST":
        form = chart_account_add(request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        
        data = form.mapped_data
        result,account,message = account_save_helper(request,entity,data)
        if result == "success":
            modal = f"Update {account.account_name}"
            mode = "view"
            token = account.token
            account_group = account.account_group.token
            account_type = makeToken(request,account.account_type) if account.account_type else None
            account_parent = account.account_parent.token if account.account_parent else ""
            account_cashflow = account.account_cashflow.token if account.account_cashflow else ""
            type_list,parent_list = account_type_list(request,account.account_group,account.account_type,entity)
            parent = False
            oci = True if account.account_class == "oci" else False
            if account.account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                parent_list,parent = account_parent_list(account.account_group,entity)
             
            x, existed = account_check_data(request, entity, token)
            exist = existed
        else:
            return JsonResponse({"status": result, "message": "Failed to save account","error": message})
    else:
        token = request.GET.get("token")
        account, existed = account_check_data(request, entity, token)
        if account:
            modal = f"Update {account.account_name}"
            mode = request.GET.get("mode")
            account_group = account.account_group.token
            account_type = makeToken(request,account.account_type) if account.account_type else None
            account_parent = account.account_parent.token if account.account_parent else ""
            account_cashflow = account.account_cashflow.token if account.account_cashflow else ""
            type_list,parent_list = account_type_list(request,account.account_group,account.account_type,entity)
            parent = False
            oci = True if account.account_class == "oci" else False

            if account.account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                parent_list,parent = account_parent_list(account.account_group,entity)
                
            exist = existed
        else:
            modal = "Add Account"
            mode = "add"
            account_group = ""
            account_type = ""
            account_parent = ""
            account_cashflow = ""
            type_list = []
            parent_list = []
            parent = False
            oci = False
            exist = False
    
    groups = getListGroups(request,entity)
    if getattr(entity.settings.filter(settings_id="settings_oci_enabled").first(),"settings_value","false"):
        groups = groups.exclude(group_class="oci")

    cashflows = getListCashflows(request,entity)
    context = {
        "modal_title": modal,
        "mode": mode,
        "account_group": account_group,
        "account_type": account_type,
        "account_parent": account_parent,
        "account_cashflow": account_cashflow,
        "type_list": type_list,
        "parent": parent,
        "oci": oci,
        "parent_list": parent_list,
        "token": token,
        "account": account,
        "cashflows": cashflows,
        "groups":groups,
        "exist": exist
    }
    html_modal = render_to_string("chart_panel_new_account_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

def account_save_helper(request,entity,data):
    try:
        with transaction.atomic():
            account_code = data["account_code"]
            account_code_alt = data["account_code_alt"]
            account_name = data["account_name"]
            account_description = data["account_description"]
            account_form_group = request.POST.get("group") if request.POST.get("group") else None
            account_form_parent = request.POST.get("parent") if request.POST.get("parent") else None
            account_form_type = readToken(request,request.POST.get("type_")) if request.POST.get("type_") else None
            account_form_cashflow = request.POST.get("cashflow") if request.POST.get("cashflow") else None

            token = request.POST.get("token")
            account, existed = account_check_data(request, entity, token)
            account_cashflow = fetchObject(account_form_cashflow,entity.cashflows)

            if account and existed:
                group = account.account_group
                account_form_type = account.account_type
                account_form_parent = account.account_parent
            else:
                group = fetchObject(account_form_group,entity.groups)
                account_form_parent = fetchObject(account_form_parent,entity.accounts)

            if not group:
                raise Exception("Missing required fields (ACCOUNT GROUP)")

            if not account_code:
                raise Exception("Missing required fields (ACCOUNT CODE)")

            if not account_name:
                raise Exception("Missing required fields (ACCOUNT NAME)")
            
            account_token = account.token if account else None
            account_class,account_class_sub,account_type,account_balance,account_nominal,account_parent,error = account_helper(request,entity,group,account_form_type,account_form_parent,account_token,False)

            if error:
                raise Exception(error)
                        
            if account:
                p_checked = permCheck(request, "account_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.accounts.filter(account_code=account_code).exclude(pk=account.pk).exists()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"accounts","update","",account)
                account.account_group = group
                account.account_class = account_class
                account.account_class_sub = account_class_sub
                account.account_code = account_code
                account.account_code_alt = account_code_alt
                account.account_name = account_name
                account.account_description = account_description
                account.account_type = account_type
                account.account_balance = account_balance
                account.account_nominal = account_nominal
                account.account_parent = account_parent
                account.account_cashflow = account_cashflow
                account.save()
                create_log(request,entity,"accounts","update","",account,log)
            else:
                p_checked = permCheck(request, "account_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.accounts.filter(account_code=account_code).first()
                if exists:
                    raise Exception("Code already exists")
                account = entity.accounts.create(
                    account_group = group,
                    account_class = account_class,
                    account_class_sub = account_class_sub,
                    account_code = account_code,
                    account_code_alt = account_code_alt,
                    account_name = account_name,
                    account_description = account_description,
                    account_type = account_type,
                    account_balance = account_balance,
                    account_nominal = account_nominal,
                    account_parent = account_parent,
                    account_cashflow = account_cashflow,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"accounts","add","",account)
            return "success", account, f"{account_name} has been saved"
    except Exception as e:
        return "error", None, str(e)      
  
def account_helper(request,entity,group,account_form_type,account_form_parent,account_token,multi):   
    valid_types = None
    group_class = group.group_class
    group_class_sub = group.group_class_sub
    account_balance = None
    account_nominal = None
    account_type = account_form_type

    try:
        if multi:
            account_parent = entity.accounts.filter(account_code=account_form_parent).first()
        else:
            account_parent = account_form_parent

        def balance(account_type):
            group_balance = None
            if account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                if not account_parent:
                    raise Exception("Missing required fields (PARENT ACCOUNT)")
                if account_type in ["contra","contra_imp","contra_dep","contra_ada"]:
                    group_balance = "credit" if account_parent.account_balance == "debit" else "debit"
                else:
                    group_balance = account_parent.account_balance
            else:
                group_balance = group.group_balance
            return group_balance
        
        def nominal(account_type):
            group_nominal = None
            if account_type in ["summary","prior","policy"]:
                group_nominal = "nominal"
            else:
                group_nominal = group.group_nominal
            return group_nominal
        
        if group_class == "asset":
            valid_types = [item["type"] for item in ACCOUNT_TYPE_ASSET]
            account_balance = balance(account_type)
            account_nominal = nominal(account_type)
        elif group_class == "liability":
            valid_types = [item["type"] for item in ACCOUNT_TYPE_LIABILITY]
            account_balance = balance(account_type)
            account_nominal = nominal(account_type)
        elif group_class == "equity":
            valid_types = [item["type"] for item in ACCOUNT_TYPE_EQUITY]
            account_balance = balance(account_type)
            account_nominal = nominal(account_type)
            if account_form_type == "cumulative":
                exist_cumulative = entity.accounts.filter(account_type="cumulative").exclude(token=account_token).exists() if account_token else entity.accounts.filter(account_type="cumulative").exists()
                if exist_cumulative:
                    raise Exception("Cumulative account already exists")
            elif account_form_type == "summary":
                exist_summary = entity.accounts.filter(account_type="summary").exclude(token=account_token).exists() if account_token else entity.accounts.filter(account_type="summary").exists()
                if exist_summary:
                    raise Exception("Summary account already exists")
            elif account_form_type == "prior":
                exist_prior = entity.accounts.filter(account_type="prior").exclude(token=account_token).exists() if account_token else entity.accounts.filter(account_type="prior").exists()
                if exist_prior:
                    raise Exception("Change in prior period account already exists")
            elif account_form_type == "policy":
                exist_policy = entity.accounts.filter(account_type="policy").exclude(token=account_token).exists() if account_token else entity.accounts.filter(account_type="policy").exists()
                if exist_policy:
                    raise Exception("Change in policy account already exists")
        elif group_class == "pl":
            valid_types = [item["type"] for item in ACCOUNT_TYPE_PL]
            account_balance = balance(account_type)
            account_nominal = nominal(account_type)
        elif group_class == "oci":
            account_balance = balance(account_type)
            account_nominal = nominal(account_type)

        if not group_class:
            raise Exception("Missing required fields (ACCOUNT GROUP)")
        
        if group_class == "oci":
            if not account_parent:
                raise Exception("Missing required fields (PARENT ACCOUNT)")
        else:
            if group_class == "pl":
                if not group_class_sub in ["income","expense"]:
                    raise Exception("Missing required fields (ACCOUNT CATEGORY)")
            if not account_type in valid_types:
                raise Exception("Missing required fields (ACCOUNT TYPE)")
            else:
                if account_type in ["cash","petty","bank"]:
                    if group_class_sub == "noncurrent":
                        raise Exception("Group selected cannot be a non current only")
                if account_type in ["subsidiary","inventory","tax"]:
                    if group_class_sub in ["current","noncurrent"]:
                        raise Exception("Group selected cannot be current or non current only")
                if account_type in ["property_inv","property","bio","intangible","others","progress"]:
                    if group_class_sub == "current":
                        raise Exception("Group selected cannot be current group only")
                if account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                    if not account_parent:
                        raise Exception("Missing required fields (PARENT ACCOUNT)")
        
        if not account_balance:
            raise Exception("Missing required fields (ACCOUNT GROUP)")

        if not account_nominal:
            raise Exception("Missing required fields (ACCOUNT GROUP)")
        
        return group_class,group_class_sub,account_type,account_balance,account_nominal,account_parent,""
    except Exception as e:
        return None,None,None,None,None,None, e

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("account_delete", mode="json")
def account_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == "POST":
        token = request.POST.get("token")
        account, existed = account_check_data(request, entity, token)
        form = chart_account_remove(account,request.POST)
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
                    return JsonResponse({"status":"error","message": "Account is being referenced"})
                else:
                    create_log(request,entity,"accounts","delete","",account)
                    account.delete()
                    return JsonResponse({"status":"success","message": "Account has been removed"})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove account","error": "Account is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove account","error": str(e)})

    return JsonResponse({"status":"error","message": "Failed to remove account","reload":""})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def account_cat(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    token = request.GET.get("token")
    group = fetchObject(token,entity.groups)

    type_list,oci_list = account_type_list(request,group,"",entity)

    oci = True if group.group_class == "oci" else False

    html = render_to_string("chart_panel_new_account_type_modal.html", {
        "type": token,
        "type_list": type_list,
        "parent_list": oci_list,
        "oci": oci,
    })

    return HttpResponse(html)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def account_par(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    token = request.GET.get("token")
    type_id = readToken(request,token)
    
    token_group = request.GET.get("token_group") if type_id in ["adjunct","contra","contra_imp","contra_dep","contra_ada"] else None
    group = fetchObject(token_group,entity.groups)

    parent_list,parent = account_parent_list(group,entity)

    html = render_to_string("chart_panel_new_account_parent_modal.html", {
        "type": token,
        "parent_list": parent_list,
        "parent": parent,
    })
    
    return HttpResponse(html)

@csrf_protect
@login_required
@rate_limit("ALL", "200/m")
def account_code(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    token = request.GET.get("token")
    code = request.GET.get("code")
    
    account = fetchObject(token,entity.accounts)
    if account:
        exists = entity.accounts.filter(account_code=code).exclude(pk=account.pk).exists()
    else:
        exists = entity.accounts.filter(account_code=code).exists()

    return JsonResponse({"status": "error" if exists else "success"})

def account_check_data(request,entity,token):
    account = fetchObject(token,entity.accounts)

    existed = False
    if account:
        oci_count = entity.accounts.filter(account_class="oci",account_type=account.pk).exists()
        entry_parent_count = entity.accounts.filter(account_parent=account.pk).exists()

        entry_count = entity.entries.filter(entry_account_id=account.pk).exists()
        entry_prior_count = entity.entries.filter(entry_prior_id=account.pk).exists()

        control_count = entity.fields.filter(account_id=account.pk).exists()

        sub_count = entity.sub_accounts.filter(sub_account_id=account.pk).exists()

        if oci_count or entry_parent_count or entry_count or entry_prior_count or control_count or sub_count:
            existed = True

    return account, existed

def account_type_list(request,group,account,entity):
    type_list = []
    oci_list = []
    if not group:
        return type_list,oci_list
    
    group_class = group.group_class
    if group_class == "asset":
        type_list =  ACCOUNT_TYPE_ASSET
        for t in type_list:
            t["token"] = makeToken(request,t["type"])
            t["group"] = str(group.token)
    elif group_class == "liability":
        type_list =  ACCOUNT_TYPE_LIABILITY
        for t in type_list:
            t["token"] = makeToken(request,t["type"])
            t["group"] = str(group.token)
    elif group_class == "equity":
        type_list =  ACCOUNT_TYPE_EQUITY
        for t in type_list:
            t["token"] = makeToken(request,t["type"])
            t["group"] = ""
            if t["type"] == "cumulative":
                if account == "cumulative":
                    t["void"]  = False
                else:
                    t["void"] = entity.accounts.filter(account_type="cumulative").exists()
            elif t["type"]  == "summary":
                if account == "summary":
                    t["void"]  = False
                else:
                    t["void"] = entity.accounts.filter(account_type="summary").exists()
            elif t["type"]  == "prior":
                if account == "prior":
                    t["void"]  = False
                else:
                    t["void"] = entity.accounts.filter(account_type="prior").exists()
            elif t["type"]  == "policy":
                if account == "policy":
                    t["void"]  = False
                else:
                    t["void"] = entity.accounts.filter(account_type="policy").exists()
            else:
                t["void"]  = False
    elif group_class == "pl":
        type_list =  ACCOUNT_TYPE_PL
        for t in type_list:
            t["token"] = makeToken(request,t["type"])
            t["group"] = str(group.token)
    elif group_class == "oci":
        type_list = []
        oci_list = entity.accounts.filter(account_class="equity",account_type="oci")
    return type_list,oci_list

def account_parent_list(group,entity):
    parent_list = []
    if not group:
        return parent_list, False
    
    parent_list = entity.accounts.filter(account_group=group).exclude(account_type__in=["adjunct","contra","contra_imp","contra_dep","contra_ada"])
    parent = True

    return parent_list,parent

def chart(request,entity):
    chart_list = []
    settings_oci_enabled = getattr(entity.settings.filter(settings_id="settings_oci_enabled").first(),"settings_value","false").lower() == "true"
    string_asset = getattr(entity.settings.filter(settings_id="string_asset").first(),"settings_value","Assets")
    string_liability = getattr(entity.settings.filter(settings_id="string_liability").first(),"settings_value","Liabilities")
    string_equity = getattr(entity.settings.filter(settings_id="string_equity").first(),"settings_value","Equity")
    string_pl = getattr(entity.settings.filter(settings_id="string_pl").first(),"settings_value","Revenue")
    string_oci = getattr(entity.settings.filter(settings_id="string_oci").first(),"settings_value","Other Comprehensive Income")
    

    def build_groups(group_class):
        result = []

        groups = entity.groups.filter(group_class=group_class)

        for group in groups:
            accounts = entity.accounts.filter(account_group_id=group.pk).exclude(account_type__in=["adjunct","contra","contra_imp","contra_dep","contra_ada"])

            account_list = []

            for account in accounts:
                contra_accounts = entity.accounts.filter(
                    account_parent=account,
                    account_type__in=["contra","contra_imp","contra_dep","contra_ada"]
                )

                adjunct_accounts = entity.accounts.filter(
                    account_parent=account,
                    account_type="adjunct"
                )

                sub_accounts = account.sub_accounts.all()
                account_list.append((
                    account,
                    contra_accounts,
                    adjunct_accounts,
                    sub_accounts
                ))

            result.append((group, account_list))
        return result
    
    chart_list.append((string_asset, build_groups("asset")))
    chart_list.append((string_liability, build_groups("liability")))
    chart_list.append((string_equity, build_groups("equity")))
    chart_list.append((string_pl, build_groups("pl")))

    if settings_oci_enabled:
        chart_list.append((string_oci, build_groups("oci")))

    return chart_list

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_view", mode="json")
def account_journal(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    total_debit = 0
    total_credit = 0
    
    account_js = request.GET.get("account")
    account = fetchObject(account_js,entity.accounts)
    if not account:
        return redirect(reverse("chart_view"))
    
    journals = entity.journals.select_related("journal_fund","journal_bank").filter(entries__entry_account=account).distinct()
    journal_rows = []
    engine=AccountEntry(request,entity)
    engine_delete=DeleteEntry(request,entity)
    journals=list(journals)
    remove_map=engine_delete.process_bulk(journals)
    

    info = f"Account: {account.account_code} {account.account_name}"
    count = 0
    for j in journals:
        j.reload = "chart"
        j.debit, j.credit, j.has_entries = engine.process(j,account)
        j.remove=remove_map.get(j.token,False)
        if j.entries.filter(entry_remittance_type="dep").exists():
            j.dep = True
        if j.entries.filter(entry_remittance_type="col").exists():
            j.col = True
        
        if j.has_entries:
            total_debit += j.debit
            total_credit += j.credit
            journal_rows.append(j)

    context = {
        "account": account_js,
        "journals":journal_rows,
        "debit":total_debit,
        "credit":total_credit,
        "type":"account",
    }
    html_journal = render_to_string("ledger_panel_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})

def safe_get(row, idx):
    return row[idx] if idx < len(row) else ""



#SUB ACCOUNT
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("account_add", mode="json")
def sub_account_multi(request):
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
                        sub_code = safe_get(row, 1).strip()
                        sub_name = safe_get(row, 2).strip()
                        sub_description = safe_get(row, 3).strip()
                        sub_form_account = safe_get(row, 0).strip()
                        
                        sub_account = entity.accounts.filter(account_code=sub_form_account).first()
                        if not sub_code:
                            raise Exception("Missing sub account code")
                    
                        if not sub_name:
                            raise Exception("Missing sub account name")
                        
                        if not sub_account:
                            raise Exception("Missing account")
                            
                        if not sub_account.account_type in ["subsidiary","inventory","property_inv","property","bio","intangible","others","progress"]:
                            raise Exception("Account not allowed - only subsidiary, inventory, investment property, ppe, biological assets, intangible property, construction in progress, and other assets are allowed")
                            
                        exists = entity.sub_accounts.filter(sub_account=sub_account,sub_code=sub_code).first()
                        if exists:
                            raise Exception("Duplicate sub account code")
 
                        sub_item = entity.sub_accounts.create(
                            sub_code = sub_code,
                            sub_name = sub_name,
                            sub_account = sub_account,
                            sub_description = sub_description,
                            entity_id = request.entity.token
                        )
                        create_log(request,entity,"sub_accounts","add","",sub_item)
                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": "Succeeded in importing but may not include invalid sub account categories","error":errors})
            else:
                return JsonResponse({"status": "success", "message": "Succeeded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to import sub account categories","error":str(e)})
    return JsonResponse({"status": "error", "message": "Failed to import sub account categories"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def sub_account_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    if request.method == "POST":
        form = chart_sub_account_add(request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        
        
        data = form.mapped_data
        result,sub_item,message = sub_account_save_helper(request,entity,data)
        if result == "success":
            modal = f"Update {sub_item.sub_name}"
            mode = "view"
            token = sub_item.token
            x, existed = sub_account_check_data(request, entity, token)
            exist = existed
        else:
            return JsonResponse({"status": result, "message": "Failed to save account","error": message})
    else:
        token = request.GET.get("token")
        sub_item, existed = sub_account_check_data(request, entity, token)
        if sub_item:
            modal = f"Update {sub_item.sub_name}"
            mode = request.GET.get("mode")                
            exist = existed
        else:
            modal = "Add Sub Account Category"
            mode = "add"
            exist = False
    
    accounts = getListAccounts(request,entity).filter(account_type__in=["subsidiary","inventory","property_inv","property","bio","intangible","others","progress"])
    context = {
        "modal_title": modal,
        "mode": mode,
        "accounts": accounts,
        "token": token,
        "sub_item": sub_item,
        "exist": exist
    }
    html_modal = render_to_string("chart_panel_new_sub_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

def sub_account_check_data(request,entity,token):
    sub_account = fetchObject(token,entity.sub_accounts)

    existed = entity.fields.filter(sub_account_id=sub_account.pk).exists() if sub_account else False
    return sub_account, existed

def sub_account_save_helper(request,entity,data):
    try:
        with transaction.atomic():
            sub_code = data["sub_code"]
            sub_name = data["sub_name"]
            sub_description = data["sub_description"]
            sub_form_account = request.POST.get("account") if request.POST.get("account") else None

            token = request.POST.get("token")
            sub_item, existed = sub_account_check_data(request, entity, token)

            if sub_item and existed:
                sub_account = sub_item.sub_account
            else:
                sub_account = fetchObject(sub_form_account,entity.accounts)

            if not sub_code:
                raise Exception("Missing required fields (ACCOUNT CODE)")

            if not sub_name:
                raise Exception("Missing required fields (ACCOUNT NAME)")
            
            if not sub_account:
                raise Exception("Missing required fields (ACCOUNT)")


            if not sub_account.account_type in ["subsidiary","inventory","property_inv","property","bio","intangible","others","progress"]:
                raise Exception("Invalid account")
            
            if sub_item:
                p_checked = permCheck(request, "account_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.sub_accounts.filter(sub_code=sub_code).exclude(pk=sub_item.pk).exists()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"sub_accounts","update","",sub_item)
                sub_item.sub_code = sub_code
                sub_item.sub_name = sub_name
                sub_item.sub_account = sub_account
                sub_item.sub_description = sub_description
                sub_item.save()
                create_log(request,entity,"sub_accounts","update","",sub_item,log)
            else:
                p_checked = permCheck(request, "account_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.sub_accounts.filter(sub_account=sub_account,sub_code=sub_code).first()
                if exists:
                    raise Exception("Code already exists")
                sub_item = entity.sub_accounts.create(
                    sub_code = sub_code,
                    sub_name = sub_name,
                    sub_account = sub_account,
                    sub_description = sub_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"sub_accounts","add","",sub_item)
            return "success", sub_item, f"{sub_name} has been saved"
    except Exception as e:
        return "error", None, str(e)     
        
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("account_delete", mode="json")
def sub_account_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == "POST":
        token = request.POST.get("token")
        sub_item, existed = sub_account_check_data(request, entity, token)
        form = chart_sub_account_remove(sub_item,request.POST)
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
                    return JsonResponse({"status":"error","message": "Sub account category is being referenced"})
                else:
                    create_log(request,entity,"sub_accounts","delete","",sub_item)
                    sub_item.delete()
                    return JsonResponse({"status":"success","message": "Sub account category has been removed"})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove sub account category","error": "Sub Account Category is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove sub account category","error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to remove sub account category","reload":""})