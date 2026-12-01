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
from .forms_budget import budget_add,budget_remove
from .journal_engine import BudgetEntry,DeleteEntry
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getCutoffPeriod,getFundLabel,getJournalLabel,getCutoffRange2
from .unified_functions_main import getListAccounts,getListCutoffs
from .utils.decorators import perm_required,rate_limit
from .dashboard_logs import create_log

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("budget_view")
def budget_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    cutoff_js = request.GET.get("cutoffs")
    cutoff = readToken(request,cutoff_js)
    period = getCutoffPeriod(request,entity,cutoff)
    budget_list = budgetHelper(request,entity,period)
    
    cutoffs = getListCutoffs(request,entity)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("budget_panel_list.html", {"budget_list": budget_list}, request=request)
        return JsonResponse({"html_body": html_body})

    breadcrumbs = updateBreadcrumbs(request, "Budget Accounts", url=reverse('budget_view'))
    return render(request, "budget_panel.html", {
        "budget_list": budget_list,
        "cutoffs": cutoffs,
        "breadcrumbs": breadcrumbs,
        "year": now().year, 
        })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def budget_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    if request.method == "POST":
        form = budget_add(request.POST)

        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        
        data = form.mapped_data
        result,budget_item,message = saveHelper(request,entity,data)
        if result == "success":
            type = budget_item.budget_type
            modal = f"Update {type}"
            mode = "view"
            token = budget_item.token
            parent = budget_item.budget_parent_id
            period = budget_item.budget_period
        else:
            return JsonResponse({"status": result, "message": "Failed to save item","error": message})
    else:
        budget = request.GET.get("budget")
        token = request.GET.get("token")
        parent = fetchObject(budget,entity.budgets,"token")
        budget_item = fetchObject(token,entity.budgets)
        if budget_item:
            type = budget_item.budget_type
            modal = f"Update {type}"
            mode = request.GET.get("mode") 
            period = budget_item.budget_period
        else:
            type = request.GET.get("type")
            modal = f"Add {type}"
            mode = "add" 
            cutoff_js = request.GET.get("cutoffs")
            period = getCutoffPeriod(request,entity,readToken(request,cutoff_js))

    accounts = getListAccounts(request,entity)
    context = {
        "modal_title": modal,
        "modal_url": "budget_get",
        "token": token,
        "mode": mode,
        "type": type,
        "accounts": accounts,
        "budget": budget_item,
        "parent": parent,
        "period": makeToken(request,period) if period else "",
    }
    html_modal = render_to_string("budget_panel_new.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("budget_delete", mode="json")
def budget_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        token = request.POST.get("token")
        budget = fetchObject(token,entity.budgets)
        if budget:
            form = budget_remove(budget,request.POST)
            if not form.is_valid():
                error_messages = [
                    f"{form.fields[fields].label}: {err}"
                    for fields, errors in form.errors.items()
                    for err in errors
                ]
                return JsonResponse({"status": "error","message":error_messages})
            
            with transaction.atomic():
                try:
                    create_log(request,entity,"budgets","delete","",budget)
                    budget.delete()
                    return JsonResponse({"status":"success","message": "Budget has been removed"})
                except ProtectedError as e:
                    return JsonResponse({"status":"error","message": "Failed to remove budget","error": "Budget is protected"})
                except Exception as e:
                    return JsonResponse({"status":"error","message": "Failed to remove budget", "error": str(e)})

    return JsonResponse({"status":"error","message": "Failed to remove budget"})
   
def saveHelper(request,entity,data):
    try:
        with transaction.atomic():
            token = request.POST.get("token")
            budget = fetchObject(token,entity.budgets)
            if budget:
                p_checked = permCheck(request, "budget_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                budget_type = budget.budget_type
                budget_period = budget.budget_period
                budget_category,budget_office,budget_account,budget_date,budget_code,budget_name,budget_reference,budget_amount = saveHelperValidation(request,entity,budget_type,None,data)
                
                log = create_log(request,entity,"budgets","update","",budget)
                budget.budget_period = budget_period
                budget.budget_office = budget_office
                budget.budget_category = budget_category
                budget.budget_account = budget_account
                budget.budget_date = budget_date
                budget.budget_code = budget_code
                budget.budget_name = budget_name
                budget.budget_reference = budget_reference
                budget.budget_amount = budget_amount
                budget.save()
                create_log(request,entity,"budgets","update","",budget,log)
            
            if not budget:
                p_checked = permCheck(request, "budget_add", mode="json")
                if p_checked is not True:
                    return p_checked
                
                budget_type = request.POST.get("type")
                budget_parent = fetchObject(request.POST.get("budget"),entity.budgets)
                
                if budget_parent:
                    budget_period = budget_parent.budget_period
                    budget_category,budget_office,budget_account,budget_date,budget_code,budget_name,budget_reference,budget_amount = saveHelperValidation(request,entity,budget_type,budget_parent,data)

                    budget = entity.budgets.create(
                        budget_type = budget_type,
                        budget_period = budget_period,
                        budget_parent = budget_parent,
                        budget_office = budget_office,
                        budget_category = budget_category,
                        budget_account = budget_account,
                        budget_date = budget_date,
                        budget_code = budget_code,
                        budget_name = budget_name,
                        budget_reference = budget_reference,
                        budget_amount = budget_amount
                    )

                if not budget_parent:
                    budget_period = readToken(request,request.POST.get("period")) if request.POST.get("period") else None
                    budget_category,budget_office,budget_account,budget_date,budget_code,budget_name,budget_reference,budget_amount = saveHelperValidation(request,entity,budget_type,None,data)
                    
                    budget = entity.budgets.create(
                        budget_type = budget_type,
                        budget_period = budget_period,
                        budget_category = budget_category,
                        budget_name = budget_name,
                    )
                
                create_log(request,entity,"budgets","add","",budget)
            return "success", budget, "Budget item has been saved"
    except Exception as e:
        return "error", None, str(e)
        
def saveHelperValidation(request,entity,type,parent,data):
    budget_office = None
    budget_category = None
    budget_account = None
    budget_date = None
    budget_code = None
    budget_name = None
    budget_reference = None
    budget_amount = Decimal(0.00)

    if not type in ["office","category","account","budget"]:
        raise Exception("Type not found")

    if type == "office":
        budget_category == "office"
        budget_office = fetchObject(request.POST.get("office"),entity.offices)
        if not budget_office:
            raise Exception("Office is required")
                
    if type == "category":
        budget_category == "category"
        budget_office = parent.budget_office if parent else None        
        budget_name = data["budget_name"]
        if not budget_name:
            raise Exception("Name is required")

    if type == "account":
        budget_category == "account"
        budget_account = fetchObject(request.POST.get("account"),entity.accounts)  
        if not budget_account:
            raise Exception("Account is required")
                
    if type == "budget":
        budget_date = data["budget_date"]
        budget_code = data["budget_code"]
        budget_name = data["budget_name"]
        budget_reference = data["budget_reference"]
        budget_amount = data["budget_amount"]
        if not (budget_date and budget_code and budget_name and budget_reference):
            raise Exception("Budget information is required")
    
    return budget_category,budget_office,budget_account,budget_date,budget_code,budget_name,budget_reference,budget_amount

def budgetHelper(request, entity, period):
    budget_list = []

    budget = entity.budgets.filter(budget_period=period,budget_parent=None).first()
    if not budget:
        return budget_list
    
    def build_items(parent, indent=0):
        items = [{
            "item": parent,
            "children": [],
            "indent": indent,
            "indent_style": mark_safe(
                f'style="padding-left: {indent}px !important;"'
                if indent else ''
            )
        }]
        items[0]["children"] = build_items_children(parent, parent.budget_name, indent + 50)
        return items

    def build_items_children(parent, label, indent=0):
        items = []
        for b in parent.budgets.all().order_by("budget_name"):
            items.append({
                "item": b,
                "label": label,
                "children": build_items_children(b, label, indent + 50),
                "indent": indent,
                "indent_style": mark_safe(
                    f'style="padding-left: {indent}px !important;"'
                    if indent else ''
                )
            })
        return items

    budget_list = build_items(budget)

    budgets = entity.budgets.filter(budget_period=period)
    budget_entries = entity.budget_entries.filter(entry_budget__in=budgets)
    actual_totals = {}
    for entry in budget_entries:
        if entry.entry_budget.budget_type == "budget":
            actual_totals[entry.entry_budget_id] = (actual_totals.get(entry.entry_budget_id, 0) + (entry.entry_amount or 0))

    def calculate_total(i):
        b = i["item"]

        if not i["children"]:
            if b.budget_type == "budget":
                amount = b.budget_amount or 0
                actual = actual_totals.get(b.token, 0)
            else:
                amount = 0
                actual = 0

            b.budget_amount = amount
            b.budget_actual = actual
            b.budget_difference = amount - actual

            return amount, actual

        total_amount = 0
        total_actual = 0

        for child in i["children"]:
            amount, actual = calculate_total(child)

            total_amount += amount
            total_actual += actual

        b.budget_amount = total_amount
        b.budget_actual = total_actual
        b.budget_difference = total_amount - total_actual

        return total_amount, total_actual

    for i in budget_list:
        calculate_total(i)

    return budget_list

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
@perm_required("journal_view", mode="json")
def budget_journal(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    total_amount = 0
    
    budget_js = request.GET.get("budget")
    budget = fetchObject(budget_js,entity.budgets)
    if not budget:
        return redirect(reverse("budget_view"))


    budget_list = []
    journal_rows = []
    def collect_budget_children(budget):
        budget_list.append(budget)

        children = entity.budgets.filter(
            budget_parent=budget
        )

        for child in children:
            collect_budget_children(child)

    collect_budget_children(budget)
    
    info = ""
    if budget.budget_type == "office":
        info = f"Budget: {budget.budget_office.office_code} {budget.budget_office.office_name}"
    elif budget.budget_type == "account":
        info = f"Budget: {budget.budget_account.account_code} {budget.budget_account.account_name}"
    else:
        info = f"Budget: {budget.budget_period} {budget.budget_name}"

    journals = entity.journals.filter(budget_entries__entry_budget__in=budget_list).distinct()
    engine=BudgetEntry(request,entity)
    engine_delete=DeleteEntry(request,entity)
    journals=list(journals)
    remove_map=engine_delete.process_bulk(journals)
    

    for j in journals:
        j.reload = "budget"
        j.fund = getFundLabel(request,entity,j.journal_fund_id)
        j.type = getJournalLabel(request,entity,j.journal_type)
        j.amount, j.has_entries = engine.process_2(j,budget_list)
        j.remove=remove_map.get(j.token,False)
        if j.entries.filter(entry_remittance_type="dep").exists():
            j.dep = True
        if j.entries.filter(entry_remittance_type="col").exists():
            j.col = True

        if j.has_entries:
            journal_rows.append(j)
            total_amount += j.amount

    context = {
        "journals":journal_rows,
        "amount":total_amount,
        "type":"budget"
    }
    html_journal = render_to_string("budget_panel_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def budget_entries(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    token = request.GET.get("token")
    journal = fetchObject(token,entity.journals)

    entries = journal.budget_entries.all() if journal else None

    context = {
        "token": token,
        "entity": entity,
        "entries": entries,
    }
    return render(request, "budget_panel_entries.html", context)