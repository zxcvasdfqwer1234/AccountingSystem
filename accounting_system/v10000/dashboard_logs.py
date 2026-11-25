from bs4 import BeautifulSoup
from django.utils.timezone import now
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET
from .journal_engine import MainInfo,JournalInfo,JournalEntry,CashflowEntry, PerformanceEntry, DeleteEntry
from .unified_functions_aux import resolveEntity,fetchObject,updateBreadcrumbs
from .unified_functions_main import getListLogs
from .utils.decorators import rate_limit
from ..models import Logs
import json
import zlib

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
def logs_view(request):
    if request.GET.get("logs") == "all":
        logs = getListLogs(request,None)
    else:
        entity, redirect_response = resolveEntity(request)
        if redirect_response:
            return redirect_response
        logs = getListLogs(request,entity)

    limit = request.GET.get("limit")
    if limit:
        if not request.GET.get("limit") == "none":
            logs = logs.order_by("-log_date")[:100]
        html_modal = render_to_string("logs_panel_modal.html", {
            "logs": logs
            }, request=request)
        return JsonResponse({"html_modal": html_modal})
    else:
        logs = logs.order_by("-log_date")[:100]
    
    breadcrumbs = updateBreadcrumbs(request, "Logs", url=reverse('logs_view'))
    return render(request, "logs_panel.html", {
        "logs": logs,
        "breadcrumbs":breadcrumbs})

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
def logs_more(request):
    if request.GET.get("logs") == "all":
        logs = getListLogs(request,None)
    else:
        entity, redirect_response = resolveEntity(request)
        if redirect_response:
            return redirect_response
        logs = getListLogs(request,entity)

    html_modal = render_to_string("logs_panel_modal.html", {
        "logs": logs
        }, request=request)
    return JsonResponse({"html_modal": html_modal})

def type_label(type,label):
    description = ""
    match type:
        case "add":
            description = f"{label} has been added"
        case "update":
            description = f"{label} has been updated"
        case "delete":
            description = f"{label} has been deleted"
        case "approve":
            description = f"{label} has been approved"
        case "disapprove":
            description = f"{label} has been disapproved"
        case "modify":
            description = f"{label} has been open for modification"
    return description

def logIP(type,field,item):
    if item.status == "active":
        return f"{item.ip_address} has been allowed"
    else:
        return f"{item.ip_address} has been disallowed"

def logProfile(type,field,item):
    description = ""
    field_item = {}
    if type == "add":
        description = f"{item.fullname} has been added"
        field_item = {
            "Full Name": item.fullname,
            "Position": item.position,
            "Office": item.office
            }
    elif type == "delete":
        description = f"{item.fullname} has been deleted"
    elif type == "enable":
        description = f"{item.fullname} has been enabled"
    elif type == "disable":
        description = f"{item.fullname} has been disabled"
    elif type == "logout":
        description = f"{item.fullname} has been logged out"
    elif type == "reset":
        description = f"{item.fullname} password has been resetted"
    elif type == "update":
        match field:
            case "username":
                description = f"Username of {item.fullname} has been updated"
            case "password":
                description = f"Password of {item.fullname} has been updated"
            case "fullname":
                description = f"Full name of {item.fullname} has been updated"
                field_item = {"Full Name": item.fullname}
            case "position":
                description = f"Position of {item.fullname} has been updated"
                field_item = {"Position": item.position}
            case "office":
                description = f"Office of {item.fullname} has been updated"
                field_item = {"Office": item.office}
            case _:
                description = f"{item.fullname} has been updated"
                field_item = {
                    "Full Name": item.fullname,
                    "Position": item.position,
                    "Office": item.office
                    }

    return description,field_item

def logStorage(type,field,item):
    if type == "add":
        return f"{item.address} has been added"
    elif type == "delete":
        return f"{item.address} has been deleted"
    return None

def logEntity(type,field,item):
    description = ""
    field_item = {}
    if type == "add":
        field_item = {"Name": item.name}
        description = f"{item.name} has been added"
    elif type == "rename":
        field_item = {"Name": item.name}
        description = f"{item.name} has been renamed"
    elif type == "delete":
        field_item = {"Name": item.name}
        description = f"{item.name} has been deleted"
    elif type == "run":
        description = f"{item.name} has been activated"
    return description,field_item

def logSetting(type,field,item):
    description = ""
    field_item = {"Settings": item.settings_name,
                  "Value": item.settings_value}
    if type == "update":
        description = f"{item.settings_name} has been updated"
    return description,field_item

def logCashflows(type,field,item):
    description = ""
    field_item = {
        "Cash Flow Code": item.cashflow_code,
        "Cash Flow Name": item.cashflow_name,
        "Cash Flow Class": item.cashflow_class,
        "Cash Flow Sub Class": item.cashflow_class_sub
    }
    if type == "add":
        description = f"{item.cashflow_code} {item.cashflow_name} has been added"
    elif type == "delete":
        description = f"{item.cashflow_code} {item.cashflow_name} has been deleted"
    elif type == "update":
        description = f"{item.cashflow_code} {item.cashflow_name} has been updated"
    return description,field_item
    
def logGroups(type,field,item):
    description = ""
    field_item = {
        "Account Group Code": item.group_code,
        "Account Group Name": item.group_name,
        "Account Group Class": item.group_class,
        "Account Group Sub Class": item.group_class_sub
    }
    if type == "add":
        description = f"{item.group_code} {item.group_name} has been added"
    elif type == "delete":
        description = f"{item.group_code} {item.group_name} has been deleted"
    elif type == "update":
        description = f"{item.group_code} {item.group_name} has been updated"
    return description,field_item
    
def logAccounts(type,field,item):
    description = ""
    field_item = {
        "Account Group": item.account_group.group_name,
        "Account Code": item.account_code,
        "Account Alt Code": item.account_code_alt,
        "Account Name": item.account_name,
        "Account Class": item.account_class,
        "Account Sub Class": item.account_class_sub,
        "Account Type": item.account_type,
        "Account Parent": f"{item.account_parent.account_code} {item.account_parent.account_name}" if item.account_parent else "",
        "Account Description": item.account_description,
        "Account Cashflow": f"{item.account_cashflow.cashflow_code} {item.account_cashflow.cashflow_name}" if item.account_cashflow else "",
    } 
    if type == "add":
        description = f"{item.account_code} {item.account_name} has been added"
    elif type == "delete":
        description = f"{item.account_code} {item.account_name} has been deleted"
    elif type == "update":
        description = f"{item.account_code} {item.account_name} has been updated"
    return description,field_item

def logSubAccounts(type,field,item):
    description = ""
    field_item = {
        "Account": f"{item.sub_account.account_code} {item.sub_account.account_name}",
        "Code": item.sub_code,
        "Name": item.sub_name,
        "Description": item.sub_description, } 
    if type == "add":
        description = f"{item.sub_code} {item.sub_name} has been added"
    elif type == "delete":
        description = f"{item.sub_code} {item.sub_name} has been deleted"
    elif type == "update":
        description = f"{item.sub_code} {item.sub_name} has been updated"
    return description,field_item

def logBudgets(type,field,item):
    description = ""
    budget_parent = ""
    if item.budget_parent:
        if item.budget_parent.budget_type == "category":
            budget_parent = f"{item.budget_parent.budget_category}"
        elif item.budget_parent.budget_type == "office":
            budget_parent = f"{item.budget_parent.budget_office.office_code} {item.budget_parent.budget_office.office_name}"
        elif item.budget_parent.budget_type == "account":
            budget_parent = f"{item.budget_parent.budget_account.account_code} {item.budget_parent.budget_account.account_name}"
        else:
            budget_parent = f"{item.budget_parent.budget_name}"

    field_item = {
        "Date": item.budget_period,
        "Parent": budget_parent,
        "Office": f"{item.budget_office.office_code} {item.budget_office.office_name}" if item.budget_office else "",
        "Category": item.budget_category,
        "Account": f"{item.budget_account.account_code} {item.budget_account.account_name}" if item.budget_account else "",
        "Date": str(item.budget_date),
        "Code": item.budget_code,
        "Name": item.budget_name,
        "Reference": item.budget_reference,
        "Amount": str(item.budget_amount)
    }
    if type == "add":
        if item.budget_type == "category":
            description = f"{item.budget_period} {item.budget_category} has been added"
        elif item.budget_type == "office":
            description = f"{item.budget_period} {item.budget_office.office_code} {item.budget_office.office_name} has been added"
        elif item.budget_type == "account":
            description = f"{item.budget_period} {item.budget_account.account_code} {item.budget_account.account_name} has been added"
        else:
            description = f"{item.budget_period} {item.budget_name} has been added"
    elif type == "delete":
        if item.budget_type == "category":
            description = f"{item.budget_period} {item.budget_category} has been deleted"
        elif item.budget_type == "office":
            description = f"{item.budget_period} {item.budget_office.office_code} {item.budget_office.office_name} has been deleted"
        elif item.budget_type == "account":
            description = f"{item.budget_period} {item.budget_account.account_code} {item.budget_account.account_name} has been deleted"
        else:
            description = f"{item.budget_period} {item.budget_name} has been deleted"
    elif type == "update":
        if item.budget_type == "category":
            description = f"{item.budget_period} {item.budget_category} has been updated"
        elif item.budget_type == "office":
            description = f"{item.budget_period} {item.budget_office.office_code} {item.budget_office.office_name} has been updated"
        elif item.budget_type == "account":
            description = f"{item.budget_period} {item.budget_account.account_code} {item.budget_account.account_name} has been updated"
        else:
            description = f"{item.budget_period} {item.budget_name} has been updated"
    return description,field_item

def logBanks(type,field,item):
    description = ""
    field_item = {
        "Code": item.bank_code,
        "Name": item.bank_name,
        "Account Number": item.bank_account_number,
        "Branch": item.bank_branch,
        "Abbreviation": item.bank_abbrv,
        "Description": item.bank_description
    }
    if type == "add":
        description = f"{item.bank_code} {item.bank_name} has been added"
    elif type == "delete":
        description = f"{item.bank_code} {item.bank_name} has been deleted"
    elif type == "update":
        description = f"{item.bank_code} {item.bank_name} has been updated"
    return description,field_item

def logFunds(type,field,item):
    description = ""
    field_item = {
        "Code": item.fund_code,
        "Name": item.fund_name,
        "Description": item.fund_description
    }
    if type == "add":
        description = f"{item.fund_code} {item.fund_name} has been added"
    elif type == "delete":
        description = f"{item.fund_code} {item.fund_name} has been deleted"
    elif type == "update":
        description = f"{item.fund_code} {item.fund_name} has been updated"
    return description,field_item

def logSpecials(type,field,item):
    description = ""
    field_item = {
        "Code": item.special_code,
        "Name": item.special_name,
        "Description": item.special_description
    }
    if type == "add":
        description = f"{item.special_code} {item.special_name} has been added"
    elif type == "delete":
        description = f"{item.special_code} {item.special_name} has been deleted"
    elif type == "update":
        description = f"{item.special_code} {item.special_name} has been updated"
    return description,field_item

def logCutoffs(type,field,item):
    description = ""
    field_item = {
        "Date": str(item.cutoff_date),
        "Description": item.cutoff_description,
    }
    if type == "add":
        description = f"{item.cutoff_date} {item.cutoff_description} has been added"
    elif type == "delete":
        description = f"{item.cutoff_date} {item.cutoff_description} has been deleted"
    elif type == "update":
        description = f"{item.cutoff_date} {item.cutoff_description} has been updated"
    return description,field_item

def logOffices(type,field,item):
    description = ""
    field_item = {
        "Code": item.office_code,
        "Name": item.office_name,
        "Description": item.office_description,
        "In Charge": item.office_incharge
    }
    if type == "add":
        description = f"{item.office_code} {item.office_name} has been added"
    elif type == "delete":
        description = f"{item.office_code} {item.office_name} has been deleted"
    elif type == "update":
        description = f"{item.office_code} {item.office_name} has been updated"
    return description,field_item

def logTaxes(type,field,item):
    description = ""
    field_item = {
        "Code": item.tax_code,
        "Rate": item.tax_rate,
        "Name": item.tax_name,
        "Description": item.tax_description
    }
    if type == "add":
        description = f"{item.tax_code} {item.tax_rate} has been added"
    elif type == "delete":
        description = f"{item.tax_code} {item.tax_rate} has been deleted"
    elif type == "update":
        description = f"{item.tax_code} {item.tax_rate} has been updated"
    return description,field_item

def logTransactions(type,field,item):
    description = ""
    field_item = {
        "Code": item.transaction_code,
        "Name": item.transaction_name,
        "Description": item.transaction_description
    }
    if type == "add":
        description = f"{item.transaction_code} {item.transaction_name} has been added"
    elif type == "delete":
        description = f"{item.transaction_code} {item.transaction_name} has been deleted"
    elif type == "update":
        description = f"{item.transaction_code} {item.transaction_name} has been updated"
    return description,field_item

def logDocuments(type,field,item):
    description = ""
    field_item = {
        "Code": item.document_code,
        "Name": item.document_name,
        "Description": item.document_description
    }
    if type == "add":
        description = f"{item.document_code} {item.document_name} has been added"
    elif type == "delete":
        description = f"{item.document_code} {item.document_name} has been deleted"
    elif type == "update":
        description = f"{item.document_code} {item.document_name} has been updated"
    return description,field_item

def logFields(type,field,item):
    description = ""
    name = item.name
    field_item = {
        "Account": f"{item.account.account_code} {item.account.account_name}",
        "Sub Account": f"{item.sub_account.sub_code} {item.sub_account.sub_name}" if item.sub_account else "",
        "Office": f"{item.office.office_code} {item.office.office_name}" if item.office else "",
        "Code": item.code,
        "Name": name,
        "Number": item.number,
        "Description": item.description,
        "Address": item.info_address,
        "Contact": item.info_contact,
        "Employment": item.info_office,
        "Business": item.info_business,
        "TIN": item.info_tin,
        "Date Received": str(item.date),
        "Remarks": item.remarks,
        "Quantity": str(item.counts),
        "Method of Depreciation/Amortization": item.method,
        "Depreciation/Amortization Start": str(item.date_started),
        "Amortization End": str(item.date_ended),
        "Frequency": item.frequency,
        "Life": str(item.life),
        "Salvage": str(item.salvage),
        "Monthly": str(item.monthly),
        "Location": item.location,
        "Amortization Rate": str(item.rate),
        "Land Lot": item.property_land_lot,
        "Land Title": item.property_land_title,
        "Land Area": item.property_land_area,
        "Land Classification": item.property_land_classification,
        "Land Technical Description": item.property_land_td,
        "Building Made": item.property_bldg_made,
        "Building Floor": item.property_bldg_floor,
        "Building Area": item.property_bldg_area,
        "Road Made": item.property_road_made,
        "Road Length": item.property_road_length,
        "Road Width": item.property_road_width,
        "Road Thickness": item.property_road_thickness,
    }
    if type == "add":
        description = f"{item.code} {name} has been added"
    elif type == "delete":
        description = f"{item.code} {name} has been deleted"
    elif type == "update":
        description = f"{item.code} {name} has been updated"
    elif type == "status":
        field_item = {"Status": item.status}
        description = f"{item.code} {name} has been updated"
    return description,field_item

def logForms(type,field,item):
    description = ""
    field_item = {
        "Type": item.form_type,
        "Category": item.form_category,
        "Parent": item.form_parent.form_name if item.form_parent else "",
        "Group": f"{item.form_group.group_code} {item.form_group.group_name}" if item.form_group else "",
        "Name": item.form_name,
        "Expand": item.form_expand,
        "Note": item.form_note
    }
    if type == "add":
        description = f"{item.form_name} has been added"
    elif type == "delete":
        description = f"{item.form_name} has been deleted"
    elif type == "update":
        description = f"{item.form_name} has been updated"
    return description,field_item

def logJournals(request,entity,type,field,item):
    description = ""
    field_form = ""
    field_item = []
    if type == "add":
        description = f"{item.journal_jev} has been added"
        for i in item.budget_entries.all():
            field_item.append({
                "Request": item.journal_obr,
                "Journal": i.entry_journal.journal_jev,
                "Budget": f"{i.budget_entries.budget_code} {i.budget_entries.budget_name}",
                "Reference": i.entry_reference,
                "Filename": i.entry_filename
            })
        for i in item.attachment_entries.all():
            field_item.append({
                "Request": item.journal_obr,
                "Journal": i.entry_journal.journal_jev,
                "Attachment": f"{i.entry_attachment.document_code} {i.entry_attachment.document_name}",
                "Reference": i.entry_reference,
                "Filename": i.entry_filename
            })
        if item.journal_cashflow == "true":
            for i in item.entries.all():
                if not i.entry_account.account_type in ["cash","bank","petty"]:
                    field_item.append({
                        "Account": f"{i.entry_account.account_code} {i.entry_account.account_name}",
                        "Cashflow": f"{i.entry_cashflow.cashflow_code} {i.entry_cashflow.cashflow_name}" if i.entry_cashflow else "",
                    })
        else:
            field_item.append({
                "Cashflow": "Cashflow is not enabled",
            })
        field_form = getJEV(request,entity,item)
    elif type == "delete":
        description = f"{item.journal_jev} has been deleted"
        field_form = getJEV(request,entity,item)
    elif type == "approve":
        description = f"{item.journal_jev} has been approved"
    elif type == "disapproved":
        description = f"{item.journal_jev} has been disapproved"
    elif type == "open":
        description = f"{item.journal_jev} has been openned for modification"
    elif type == "update":
        description = f"{item.journal_jev} has been updated"
        field_form = getJEV(request,entity,item)
        if item.journal_cashflow == "true":
            for i in item.entries.all():
                if not i.entry_account.account_type in ["cash","bank","petty"]:
                    field_item.append({
                        "Account": f"{i.entry_account.account_code} {i.entry_account.account_name}",
                        "Cashflow": f"{i.entry_cashflow.cashflow_code} {i.entry_cashflow.cashflow_name}" if i.entry_cashflow else "",
                    })
        else:
            field_item.append({
                "Cashflow": "Cashflow is not enabled",
            })
    return description,field_form,field_item

def logBudgetEntries(type,field,item):
    field_item = []
    for i in item.budget_entries.all():
        field_item.append({
            "Request": item.journal_obr,
            "Journal": i.entry_journal.journal_jev,
            "Budget": f"{i.entry_budget.budget_code} {i.entry_budget.budget_name}",
        })
    description = f"{item.journal_obr} has been updated"
    return description,field_item

def logAttachmentEntries(type,field,item):
    field_item = []
    for i in item.attachment_entries.all():
        field_item.append({
            "Journal": i.entry_journal.journal_jev,
            "Document": f"{i.entry_attachment.document_code} {i.entry_attachment.document_name}",
            "Reference": i.entry_reference,
            "Filename": i.entry_filename
        })
    description = f"{item.journal_jev} has been updated"

    return description,field_item

def logCashflowEntries(type,field,item):
    field_item = []
    if field == "true":
        for i in item.entries.all():
            if not i.entry_account.account_type in ["cash","bank","petty"]:
                cashflow_label = f"{i.entry_cashflow.cashflow_code} {i.entry_cashflow.cashflow_name}" if i.entry_cashflow else ""
                field_item.append({
                    "Account": f"{i.entry_account.account_code} {i.entry_account.account_name}",
                    "Cashflow": cashflow_label,
                })
    else:
        field_item = {
            "Cashflow": "Cashflow has been disabled",
        }
    description = f"{item.journal_jev} cashflow has been toggled"
    return description,field_item

def logMerge(type,field,item):
    field_item = []
    description = f"Updated {field}: {item}"
    return description,field_item

def create_log(request,entity,model,type,field,item,logs=None):
    description = ""
    result_form = None
    result_field = []
    label = None
    match model:
        case "login":
            label = ""
            description = "User has logged in"
        case "logout":
            label = ""
            description = "User has logged out"
        case "ip":
            label = "IP"
            description = logIP(type,field,item)
        case "profile":
            label = "Profile"
            description,result_field = logProfile(type,field,item)
        case "storage":
            label = "Storage"
            description = logStorage(type,field,item)
        case "entity":
            label = "Entity"
            description,result_field = logEntity(type,field,item)
        case "permission":
            label = "Permissions"
        case "settings":
            label = "Settings"
            description = logSetting(type,field,item)
        case "forms":
            label = "Forms"
            description = logForms(type,field,item)

        #MAIN SETUP
        case "cashflows":
            label = "Cashflows"
            description,result_field = logCashflows(type,field,item)
        case "groups":
            label = "Groups"
            description,result_field = logGroups(type,field,item)
        case "accounts":
            label = "Accounts"
            description,result_field = logAccounts(type,field,item)
        case "sub_accounts":
            label = "Sub Account Categories"
            description,result_field = logSubAccounts(type,field,item)
        case "budgets":
            label = "Budget Accounts"
            description,result_field = logBudgets(type,field,item)

        #SUB SETUP
        case "bank":
            label = "Banks"
            description,result_field = logBanks(type,field,item)
        case "fund":
            label = "Funds"
            description,result_field = logFunds(type,field,item)
        case "special":
            label = "Special Accounts"
            description,result_field = logSpecials(type,field,item)
        case "cutoff":
            label = "Cutoff Dates"
            description,result_field = logCutoffs(type,field,item)
        case "office":
            label = "Offices"
            description,result_field = logOffices(type,field,item)
        case "tax":
            label = "Taxes"
            description,result_field = logTaxes(type,field,item)
        case "transaction":
            label = "Transaction Types"
            description,result_field = logTransactions(type,field,item)
        case "document":
            label = "Supporting Documents"
            description,result_field = logDocuments(type,field,item)

        #FIELDS
        case "rpt":
            label = "Real Property Tax"
            description,result_field = logFields(type,field,item)
        case "subsidiary":
            label = "Subsidiaries"
            description,result_field = logFields(type,field,item)
        case "inventory":
            label = "Inventories"
            description,result_field = logFields(type,field,item)
        case "property_inv":
            label = "Investment Properties"
            description,result_field = logFields(type,field,item)
        case "property":
            label = "Properties"
            description,result_field = logFields(type,field,item)
        case "intangible":
            label = "Intangibles"
            description,result_field = logFields(type,field,item)
        case "bio":
            label = "Biological Assets"
            description,result_field = logFields(type,field,item)
        case "progress":
            label = "Construction in Progress"
            description,result_field = logFields(type,field,item)
        case "others":
            label = "Other Assets"
            description,result_field = logFields(type,field,item)

        ##
        case "journals":
            label = "Journals"
            description,result_form,result_field = logJournals(request,entity,type,field,item)
        case "receipts":
            label = "Receipts"
            pass
        case "cashflow_entries":
            label = "Cashflow Entries"
            description,result_field = logCashflowEntries(type,field,item)
        case "budget_entries":
            label = "Budget Entries"
            description,result_field = logBudgetEntries(type,field,item)
        case "attachment_entries":
            label = "Attachment Entries"
            description,result_field = logAttachmentEntries(type,field,item)

        ##
        case "merged":
            label = "Merged of Data"
            description,result_field = logMerge(type,field,item)

        case _:
            model = None

    if model:
        result_field = json.dumps(result_field, indent=4, ensure_ascii=False)
        if logs:
            logs.log_new_form = result_form
            logs.log_new_field = result_field
            logs.save()
        else:
            log = Logs.objects.create(
                log_type = type,
                log_label = label,
                log_model = model,
                log_entity = entity,
                log_old_form = result_form,
                log_new_form = None,
                log_old_field = result_field,
                log_new_field = None,
                log_description = description,
                log_user = request.user.profile,
                log_name = request.user.profile.fullname
            )

            return log
    return None


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def log_form(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        token = request.GET.get("token")
        type = request.GET.get("type")

        if not type in ["new","old"]:
            raise Exception
        logs = fetchObject(token,Logs.objects.all())
        html = None
        if type == "new":
            html = zlib.decompress(logs.log_new_form).decode("utf-8")
        elif type == "old":
            html = zlib.decompress(logs.log_old_form).decode("utf-8")

        soup = BeautifulSoup(html, "html.parser")
        body_html = str(soup)
        
        document_head = f"""
                    <link rel="stylesheet" href="{static('bootstrap/css/bootstrap.min.css')}">
                    """

        full_html = f"""
                    <html>
                    <head>
                        <title></title>
                        {document_head}
                        <style>
                            @page {{ margin: 10mm; }}
                            body {{ margin: 0; }}

                            @media print {{
                                .page-break {{
                                    break-after: page !important;
                                    page-break-after: always !important;
                                }}

                                body {{
                                    margin: 0;
                                }}
                            }}
                        </style>
                    </head>

                    <body>
                        {body_html}
                    </body>
                    </html>
                    """

        return HttpResponse(full_html)        
    except Exception as e:
        return JsonResponse({"status": "error", "message": f"Failed to view report","error":str(e)})
    
def getJEV(request,entity,journal):
    report_form = "forms/jev_companion.html"

    main = MainInfo(entity).get_info() 
    info = JournalInfo(entity).get_info(journal)
    rows = JournalEntry(request,entity).process(journal)
    
    total_debit = sum(e.debit for e in rows)
    total_credit = sum(e.credit for e in rows)

    rendered = {
            'main': main,
            'info': info,
            'rows': rows, 
            'total_debit': total_debit,
            'total_credit': total_credit,
        }
    
    body_html = render_to_string(report_form, rendered)

    document_head = f"""
                <link rel="stylesheet" href="{static('bootstrap/css/bootstrap.min.css')}">
                """
    
    full_html = f"""
                <html>
                <head>
                    <title>JEV No. {journal.journal_jev}</title>
                    {document_head}
                    <style>
                        @page {{ margin: 10mm; }}
                        body {{ margin: 0; }}

                        @media print {{
                            .page-break {{
                                break-after: page !important;
                                page-break-after: always !important;
                            }}

                            body {{
                                margin: 0;
                            }}
                        }}
                    </style>
                </head>

                <body>
                    {body_html}
                </body>
                </html>
                """
    return bytes.fromhex(zlib.compress(full_html.encode("utf-8")).hex())