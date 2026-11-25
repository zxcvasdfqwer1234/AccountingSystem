from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render,redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from django.views.decorators.http import require_GET
from django.views.decorators.csrf import csrf_protect
from .forms_form import form_add,form_remove
from .journal_engine import BudgetEntry,DeleteEntry
from .utils.decorators import perm_required,rate_limit
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getCutoffPeriod,getFundLabel,getJournalLabel
from .unified_functions_main import getListAccounts,getListCutoffs
from .dashboard_logs import create_log

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("report_view")
def form_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    form = request.GET.get("forms")
    forms = entity.reports.filter(form_type="main")
    form_list = formHelper(request,entity,form)
    form_items = entity.reports.exclude(form_type="main").filter(form_parent_id=form) if form else None

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_form_name = render_to_string("report_form_panel_list.html", {"forms": forms, "form":form}, request=request)
        html_body = render_to_string("report_form_panel_item_list.html", {"form_list": form_list}, request=request)
        return JsonResponse({"html_body": html_body,"html_form_name": html_form_name})

    breadcrumbs = updateBreadcrumbs(request, "Report Formats", url=reverse('form_view'))
    return render(request, "report_form_panel.html", {
        "form_items": form_items,
        "forms": forms,
        "breadcrumbs": breadcrumbs,
        "year": now().year, 
        })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def form_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""

    if request.method == "POST":
        form = form_add(request.POST)

        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})

        data = form.mapped_data

        result,form_item,message = saveHelper(request,entity,data)
        if result == "success":
            modal = "Update"
            mode = "view"
            token = form_item.token
            parent = form_item.form_parent
            type = form_item.form_type
            parent_category = form_item.form_category
        else:
            return JsonResponse({"status": result, "message": "Failed to save item","error": message})
    else:
        token = request.GET.get("token")
        form_item = fetchObject(token,entity.reports)
        if form_item:
            modal = "Update"
            mode = request.GET.get("mode") 
            parent = form_item.form_parent
            type = form_item.form_type
            parent_category = form_item.form_category
        else:
            modal = "Add"
            mode = "add"
            type = request.GET.get("type")
            parent = request.GET.get("form")
            parent_category = fetchObject(parent,entity.reports,"form_category")
    groups,item,expand,name = groupHelper(request,entity,parent,form_item)
    forms = entity.reports.all()
    context = {
        "modal_title": modal,
        "modal_url": "form_get",
        "token": token,
        "mode": mode,
        "type": type,
        "forms": forms,
        "groups": groups,
        "item": item,
        "expand": expand,
        "name": name,
        "form": form_item,
        "parent": parent,
        "parent_category": parent_category
    }
    html_modal = render_to_string("report_form_panel_new.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

def saveHelper(request,entity,data):
    try:
        with transaction.atomic():
            token = request.POST.get("token")
            form = fetchObject(token,entity.reports)
            if form:
                p_checked = permCheck(request, "form_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                
                form_type = form.form_type
                form_parent = form.form_parent
                form_name,form_order,form_category,form_group,form_expand,form_note = saveHelperValidation(request,entity,form_type,form_parent,data,form)
                log = create_log(request,entity,"forms","update","",form)
                form.form_name = form_name
                form.form_order = form_order
                form.form_category = form_category
                form.form_group = form_group
                form.form_expand = form_expand
                form.form_note = form_note
                form.save()

                create_log(request,entity,"forms","update","",form,log)
            if not form:
                p_checked = permCheck(request, "form_add", mode="json")
                if p_checked is not True:
                    return p_checked
                
                form_type = request.POST.get("type")
                form_parent = fetchObject(request.POST.get("form"),entity.reports) if not form_type == "main" else None
                form_name,form_order,form_category,form_group,form_expand,form_note = saveHelperValidation(request,entity,form_type,form_parent,data)

                form = entity.reports.create(
                    form_type = form_type,
                    form_parent = form_parent,
                    form_name = form_name,
                    form_order = form_order,
                    form_category = form_category,
                    form_group = form_group,
                    form_expand = form_expand,
                    form_note = form_note
                )

                create_log(request,entity,"forms","add","",form)
            return "success", form, "Form item has been saved"
    except Exception as e:
        return "error", None, str(e)

def saveHelperValidation(request,entity,type,parent,data,item=None):
    form_name = None
    form_order = None
    form_category = None
    form_group = None
    form_expand = None
    form_note = None

    if not type in ["main","category_main","category_sub","category","group"]:
        raise Exception("Type not found")

    if type in ["main"]:
        form_name = data["form_name"]
        if not form_name:
            raise Exception("Form name is required")

    if type == "category_main":
        if not parent:
            raise Exception("Form cannot be found")
        
        form_category = data["form_category"]

        if item:
            if item.reports.exists():
                form_category = item.form_category
            
        form_name = data["form_name"]
        form_note = data["form_note"]

        if not form_category in ["position","performance","equity"]:
            raise Exception("Invalid category group")

        if item:
            existed = parent.reports.exclude(pk=item.pk).filter(form_category=form_category).exists()
        else:
            existed = parent.reports.filter(form_category=form_category).exists()

        if form_category == "position":
            form_order = 1
            if existed: raise Exception("Format for financial position already exists")
        if form_category == "performance":
            form_order = 2
            if existed: raise Exception("Format for financial performance already exists")
        if form_category == "equity":
            form_order = 3
            if existed: raise Exception("Format for changes in equity already exists")
        
        if not form_name:
            raise Exception("Name is required")
      
    last_order = entity.reports.filter(form_parent=parent).exclude(form_type__in=["main","category_main","group"]).order_by("-form_order").values_list("form_order",flat=True).first()  
    if type in ["category_sub","category"]:
        if not parent:
            raise Exception("Form cannot be found")
        
        form_name = data["form_name"]
        form_order = (int(last_order or 0) + 1) if not item else item.form_order
        form_note = data["form_note"]

        parent_category = parent.form_category
        
        form_category = data["form_category"]
        if item:
            if item.reports.exists():
                form_category = item.form_category

        if type == "category_sub":
            if parent_category == "position":
                if not form_category in ["asset","liability","equity","position"]:
                    raise Exception("Invalid category group")
            elif parent_category == "performance":
                if not form_category in ["income","expense","oci","summation","sub_summation"]:
                    raise Exception("Invalid category group")
            elif parent_category == "equity":
                if not form_category in ["equity"]:
                    raise Exception("Invalid category group")
            else:
                raise Exception("Invalid category group")
        else:
            form_expand = data["form_expand"]
            if parent_category == "position":
                if not form_category in ["asset","liability","equity","position"]:
                    raise Exception("Invalid category group")
            elif parent_category == "asset":
                if not form_category in ["asset_current","asset_noncurrent","asset"]:
                    form_category = parent_category 
            elif parent_category == "liability":
                if not form_category in ["liability_current","liability_noncurrent","liability"]:
                    form_category = parent_category 
            else:
                if not form_category in ["group","summation","sub_summation"]:
                    form_category = parent_category

        if not form_name:
            raise Exception("Name is required")
        
        if form_category in ["summation","sub_summation"]:
            form_expand = data["form_expand"]

    if type == "group":
        if not parent:
            raise Exception("Form cannot be found")
        
        form_category = data["form_category"]
        form_note = data["form_note"]
        form_expand = data["form_expand"]
        group = fetchObject(form_category,entity.groups)
        if not group:
            raise Exception("Invalid Group")
        
        main_category = getParent(parent,"category_main")
        parent_category = parent.form_parent.form_category

        for i in entity.reports.filter(form_type="group").exclude(pk=item.pk if item else None):
            if getParent(i,"category_main") != main_category:
                continue

            if i.form_group_id != group.pk:
                continue

            if group.group_class_sub != "auto":
                raise Exception("Invalid Group")

            if i.form_parent.form_parent.form_category == parent_category:
                raise Exception("Invalid Group")

        form_group = group
        form_category = parent.form_category
        form_order = group.group_code

    if type in ["summation","sub_summation"]:
        if not parent:
            raise Exception("Form cannot be found")

        form_name = parent.form_name
        form_order = (int(last_order or 0) + 1) if not item else item.form_order
        form_category =  parent.form_category
        form_expand = data["form_expand"]
        if not form_name:
            raise Exception("Name is required")

    return form_name,form_order,form_category,form_group,form_expand,form_note

def groupHelper(request,entity,parent,item):
    form = None
    groups = []
    items = False
    expand = False
    name = False
    if item:
        if item.form_parent:
            form = item.form_parent
        if item.reports.exists(): items = True
    else:
        form = fetchObject(parent,entity.reports)
    if not form: return groups,items,expand,name
    form_type = form.form_type
    form_category = form.form_category
    if form_type == "main":
        name = True
        position = form.reports.exclude(pk=item.pk).filter(form_category="position").exists() if item else form.reports.filter(form_category="position").exists()
        if not position: groups.append({"token":"position","group_name":"Position"})
        performance = form.reports.exclude(pk=item.pk).filter(form_category="performance").exists() if item else form.reports.filter(form_category="performance").exists()
        if not performance: groups.append({"token":"performance","group_name":"Performance"})
        equity = form.reports.exclude(pk=item.pk).filter(form_category="equity").exists() if item else form.reports.filter(form_category="equity").exists()
        if not equity: groups.append({"token":"equity","group_name":"Equity"})
        return groups,items,expand,name
    if not form_category: return groups,items
    if form_type == "category_main":
        name = True
        if form_category == "position":
            groups.append({"token":"asset","group_name":"Assets"})
            groups.append({"token":"liability","group_name":"Liabilities"})
            groups.append({"token":"equity","group_name":"Equity"})
            groups.append({"token":"position","group_name":"Others"})
        elif form_category == "performance":
            groups.append({"token":"income","group_name":"Income"})
            groups.append({"token":"expense","group_name":"Expense"})
            groups.append({"token":"oci","group_name":"Other Comprehensive Income"})
            groups.append({"token":"sub_summation","group_name":"Sub Total"})
            groups.append({"token":"summation","group_name":"Total"})
            expand = True
        elif form_category == "equity":
            groups.append({"token":"equity","group_name":"Equity"})
    if form_type == "category_sub":
        name = True
        if form_category == "asset":
            groups.append({"token":"asset_current","group_name":"Current"})
            groups.append({"token":"asset_noncurrent","group_name":"Non Current"})
            groups.append({"token":"asset","group_name":"Others"})
        elif form_category == "liability":
            groups.append({"token":"liability_current","group_name":"Current"})
            groups.append({"token":"liability_noncurrent","group_name":"Non Current"})
            groups.append({"token":"liability","group_name":"Others"})
        elif form_category == "position":
            groups.append({"token":"asset","group_name":"Assets"})
            groups.append({"token":"liability","group_name":"Liabilities"})
            groups.append({"token":"equity","group_name":"Equity"})
            groups.append({"token":"position","group_name":"Others"})
        elif form_category == "equity":
            groups.append({"token":"group","group_name":"Equity Group"})
            expand = True
        elif form_category == "income":
            groups.append({"token":"group","group_name":"Income Group"})
            groups.append({"token":"sub_summation","group_name":"Sub Total"})
            groups.append({"token":"summation","group_name":"Total"})
            expand = True
        elif form_category == "expense":
            groups.append({"token":"group","group_name":"Expense Group"})
            groups.append({"token":"sub_summation","group_name":"Sub Total"})
            groups.append({"token":"summation","group_name":"Total"})
            expand = True
        elif form_category == "oci":
            groups.append({"token":"group","group_name":"OCI Group"})
            groups.append({"token":"sub_summation","group_name":"Sub Total"})
            groups.append({"token":"summation","group_name":"Total"})
            expand = True
    if form_type == "category" or form_type == "group":
        if form_category == "asset":
            groups.append({"token":"asset_current","group_name":"Current"})
            groups.append({"token":"asset_noncurrent","group_name":"Non Current"})
            groups.append({"token":"asset","group_name":"Others"})
            name = True
        elif form_category == "liability":
            groups.append({"token":"liability_current","group_name":"Current"})
            groups.append({"token":"liability_noncurrent","group_name":"Non Current"})
            groups.append({"token":"liability","group_name":"Others"})
            name = True
        elif form_category == "position":
            groups.append({"token":"asset","group_name":"Assets"})
            groups.append({"token":"liability","group_name":"Liabilities"})
            groups.append({"token":"equity","group_name":"Equity"})
            groups.append({"token":"position","group_name":"Others"})
            name = True
        elif form_category == "asset_current":
            groups.append({"token":"group","group_name":"Asset Current Group"})
            name = True
            expand = True
        elif form_category == "asset_noncurrent":
            groups.append({"token":"group","group_name":"Asset Non Current Group"})
            name = True
            expand = True
        elif form_category == "liability_current":
            groups.append({"token":"group","group_name":"Liability Current Group"})
            name = True
            expand = True
        elif form_category == "liability_noncurrent":
            groups.append({"token":"group","group_name":"Liability Non Current Group"})
            name = True
            expand = True
        elif form_category == "equity":
            groups.append({"token":"group","group_name":"Equity Group"})
            name = True
            expand = True
        elif form_category == "income":
            groups.append({"token":"group","group_name":"Income Group"})
            name = True
            expand = True
        elif form_category == "expense":
            groups.append({"token":"group","group_name":"Expense Group"})
            name = True
            expand = True
        elif form_category == "oci":
            groups.append({"token":"group","group_name":"OCI Group"})
            name = True
            expand = True
        elif form_category == "group":
            expand = True
            parent_category = form.form_parent.form_category
            main_category = getParent(form,"category_main")
            
            used_groups = []

            for i in entity.reports.filter(form_type="group").exclude(pk=item.pk if item else None):
                if getParent(i,"category_main") == main_category:

                    group = i.form_group
                    if group.group_class_sub == "auto":
                        if i.form_parent.form_parent.form_category == parent_category:
                            used_groups.append(i.form_group_id)
                    else:
                        used_groups.append(i.form_group_id)

            if parent_category == "asset_current":
                groups = entity.groups.filter(group_class="asset",group_class_sub__in=["current","auto"])
            if parent_category == "asset_noncurrent":
                groups = entity.groups.filter(group_class="asset",group_class_sub__in=["noncurrent","auto"])
            if parent_category == "liability_current":
                groups = entity.groups.filter(group_class="liability",group_class_sub__in=["current","auto"])
            if parent_category == "liability_noncurrent":
                groups = entity.groups.filter(group_class="liability",group_class_sub__in=["noncurrent","auto"])
            elif parent_category == "equity":
                groups = entity.groups.filter(group_class="equity")
            elif parent_category == "income":
                groups = entity.groups.filter(group_class="pl",group_class_sub="income")
            elif parent_category == "expense":
                groups = entity.groups.filter(group_class="pl",group_class_sub="expense")
            elif parent_category == "oci":
                groups = entity.groups.filter(group_class="oci")

            groups = groups.exclude(token__in=used_groups)
    return groups,items,expand,name

def formHelper(request, entity, item, type=None):
    form = fetchObject(item, entity.reports)
    if not form:
        return []
    
    if type:
        parent = form.reports.filter(form_category=type).first() 
    else:
        parent = form
        
    def build_items(parent, indent=0):
        items = []
                
        for f in parent.reports.all().order_by("form_order"):
            items.append({
                "item": f,
                "children": build_items(f, indent + 20),
                "accounts": [
                                {
                                    "item": account,
                                    "children": [],
                                    "accounts": [
                                                    {
                                                        "item": acc,
                                                        "children": [],
                                                        "accounts": [],
                                                        "indent": indent + 40,
                                                        "indent_style": mark_safe(
                                                            f'style="padding-left: {indent + 40}px !important;"'
                                                        )
                                                    }
                                                    for acc in account.accounts_parent.all().order_by("account_code")
                                                ],
                                    "indent": indent + 40,
                                    "indent_style": mark_safe(
                                        f'style="padding-left: {indent + 40}px !important;"'
                                    )
                                }
                                for account in f.form_group.accounts.all().order_by("account_code")
                            ] if f.form_group else [],
                "indent": indent,
                "indent_style": mark_safe(
                    f'style="padding-left: {indent}px !important;"'
                    if indent else ''
                )
            })

        return items

    return build_items(parent)

def getParent(form,type=None):    
    while form and form.form_parent_id:
        form = form.form_parent

        if type and form.form_type == type:
            return form

    return form

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("form_delete", mode="json")
def form_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        token = request.POST.get("token")
        report = fetchObject(token,entity.reports)
        if report:
            form = form_remove(report,request.POST)
            if not form.is_valid():
                error_messages = [
                    f"{form.fields[fields].label}: {err}"
                    for fields, errors in form.errors.items()
                    for err in errors
                ]
                return JsonResponse({"status": "error","message":error_messages})
            
            try:
                with transaction.atomic():
                    create_log(request,entity,"forms","delete","",report)
                    report.delete()
                    return JsonResponse({"status":"success","message": "Item has been removed"})
            except ProtectedError as e:
                return JsonResponse({"status":"error","message": "Failed to remove item","error": "Item is protected"})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to remove item", "error": str(e)})

    return JsonResponse({"status":"error","message": "Failed to remove item"})

@csrf_protect
@login_required
@rate_limit("ALL","60/m")
@perm_required("form_reorder",mode="json")
def form_reorder(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    if request.method != "POST":
        return JsonResponse({"status":"error","message":"Invalid request"})

    token = request.POST.get("token")
    direction = request.POST.get("direction")

    report = fetchObject(token,entity.reports)

    if not report:
        return JsonResponse({"status":"error","message":"Form not found"})

    if report.form_type in ["main","group"]:
        return JsonResponse({"status":"error","message":"This form cannot be moved"})

    if direction not in ["up","down"]:
        return JsonResponse({"status":"error","message":"Invalid direction"})

    parent = report.form_parent

    reports = entity.reports.filter(form_parent=parent).exclude(form_type__in=["main","group"]).order_by("form_order","pk")
    reports = list(reports)

    try:
        index = next(i for i,r in enumerate(reports) if r.pk == report.pk)
    except StopIteration:
        return JsonResponse({"status":"error","message":"Form not found"})

    if direction == "up":
        if index == 0:
            return JsonResponse({"status":"error","message":"Already at the top"})
        other = reports[index - 1]

    else:
        if index == len(reports) - 1:
            return JsonResponse({"status":"error","message":"Already at the bottom"})
        other = reports[index + 1]

    try:
        with transaction.atomic():
            report.form_order, other.form_order = (other.form_order,report.form_order)
            report.save(update_fields=["form_order"])
            other.save(update_fields=["form_order"])

        return JsonResponse({
            "status":"success",
            "message":"Item has been moved"
        })

    except Exception as e:
        return JsonResponse({
            "status":"error",
            "message":"Failed to move item",
            "error":str(e)
        })