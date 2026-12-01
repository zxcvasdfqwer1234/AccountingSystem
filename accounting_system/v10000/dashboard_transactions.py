from collections import defaultdict
from datetime import datetime
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Sum,F,Value,DecimalField,Exists,OuterRef,Q,Subquery,Case,When,Count,IntegerField,Min
from django.db.models.deletion import ProtectedError
from django.db.models.functions import Coalesce
from django.http import JsonResponse,HttpResponse
from django.shortcuts import render,redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import escape
from django.utils.timezone import now
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.csrf import csrf_protect
from pathlib import Path
from .forms_transaction import form_transaction_new,form_transaction_beginning_new,form_transaction_regular_new,form_transaction_collection_new,form_transaction_delete,make_entry_form,form_budget_new,make_budget_form,make_attachment_form
from .journal_engine import DeleteEntry,UnapprovedEntry,JournalEntry
from .dashboard_logs import create_log
from ..models import File_storage
from ..common import CumulativeAccount
from .static_others import ENTRY_CONTROL
from .unified_functions_main import getList,getListBooks,getListBudgets,getListAttachments,getListFieldAccounts,getListAccounts,getListOffices
from .unified_functions_aux import fetchObject,resolveEntity,permCheck,updateBreadcrumbs,getJournalPeriod,getGETRequest,getFundLabel,getJournalLabel,getPOSTRequest,safeGet,decimalGet,allowedModification
from .utils.decorators import perm_required,rate_limit
import json
import mimetypes
import os
import pyzipper

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_view")
def transaction_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    report = getGETRequest(request,entity,"report")
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","periods","cutoffs","budgets"])

    books = getListBooks(request,entity,"common")
    breadcrumbs = updateBreadcrumbs(request, "Journals", url=reverse('transaction_view'))
    if report == "report":
        table_header = render_to_string("transaction_panel_head.html", {
            "books": books,
            "funds": funds,
            "periods": periods,
            "cutoffs": cutoffs,
            "report": report,
        }, request=request)
        
        return JsonResponse({"table_header": table_header})

    period = getGETRequest(request,entity,"period")
    page_size = getGETRequest(request,entity,"page_size_search")
    page_number = getGETRequest(request,entity,"page_number_search")
    fund_js = getGETRequest(request,entity,"fund_search")
    date_from = getGETRequest(request,entity,"date_from_search")
    date_to = getGETRequest(request,entity,"date_to_search")
    type_js = getGETRequest(request,entity,"type_search")
    jev = getGETRequest(request,entity,"jev_search")
    check = getGETRequest(request,entity,"check_search")
    name = getGETRequest(request,entity,"name_search")
    particulars = getGETRequest(request,entity,"particulars_search")

    try:
        page_size = int(page_size)
    except:
        page_size = 20

    qs=entity.journals.select_related("journal_fund","journal_bank").exclude(journal_type="beginning")

    period_start=None
    period_end=None
    if period:
        for p in periods:
            if str(p["year"]) == str(period):
                period_start=p["start"]
                period_end=p["end"]
                break

    if period_start and period_end:
        qs=qs.filter(journal_date__range=(period_start,period_end))

    fund = fetchObject(fund_js,funds)
    if fund:
        qs = qs.filter(journal_fund=fund)

    if type_js in ["general","liquidation","cash","collection"]:
        type = type_js
        qs = qs.filter(journal_type=type)
    else:
        bank = fetchObject(type_js,entity)
        if bank:
            type = f"banks|{bank.token}"
            qs = qs.filter(journal_type=type)

    if jev:
        lst = None
        lst = [x.strip() for x in jev.split(",")]
        for j in lst:
            qs = qs.filter(journal_jev__icontains=j)

    if check:
        lst = None
        lst = [x.strip() for x in check.split(",")]
        for j in lst:
            qs = qs.filter(journal_check__icontains=j)

    if name:
        lst = None
        lst = [x.strip() for x in name.split(",")]
        for n in lst:
            qs = qs.filter(Q(journal_name__icontains=n))

    if particulars:
        lst = None
        lst = [x.strip() for x in particulars.split(",")]
        for p in lst:
            qs = qs.filter(journal_particulars__icontains=p)

    if date_from:
        qs = qs.filter(journal_date__gte=date_from)

    if date_to:
        qs = qs.filter(journal_date__lte=date_to)

    qs = qs.order_by("-journal_date", "-journal_jev", "journal_type")

    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(page_number)
    engine_delete = DeleteEntry(request,entity)

    journals=list(page_obj)
    remove_map=engine_delete.process_bulk(journals)
    forApproval = entity.journals.exclude(journal_approved_status="approved").count()
    for a in journals:
        a.reload = "journal"
        a.remove=remove_map.get(a.token,False)
        if a.entries.filter(entry_remittance_type="dep").exists():
            a.dep = True
        if a.entries.filter(entry_remittance_type="col").exists():
            a.col = True

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        table_header = render_to_string("transaction_panel_head.html", {
            "books": books,
            "funds": funds,
            "journals": journals,
            "periods": periods,
            "page_obj": page_obj,
            "page_size": page_size,
            "selected_period": period,
            "forApproval": forApproval,
            "filters": request.GET,
            "report": report,
        }, request=request)
        table_body = render_to_string("transaction_panel_body.html", request=request)
        table_html = render_to_string("transaction_panel_list.html", {
            "journals": journals,
            "page_obj": page_obj,
            "page_size": page_size,
            "selected_period": period,
            "filters": request.GET,
        }, request=request)
        pagination_html = render_to_string("transaction_panel_page.html", {
            "journals": journals,
            "page_obj": page_obj,
            "page_size": page_size,
            "selected_period": period,
        }, request=request)
        result = JsonResponse({"table_header": table_header, "table_body": table_body, "table_html": table_html, "pagination_html": pagination_html})
        return result

    return render(request, "transaction_panel.html", {
        "books": books,
        "funds": funds,
        "journals": journals,
        "periods": periods,
        "page_obj": page_obj,
        "page_size": page_size,
        "selected_period": period,
        "forApproval": forApproval,
        "filters": request.GET,
        "breadcrumbs":breadcrumbs,
        "year": now().year,
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_journal_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    s = None
    message = ""
    if request.method == "POST":
        try:
            p_checked = permCheck(request, "journal_edit", mode="json")
            if p_checked is not True:
                return p_checked
                
            token = request.POST.get("token")
            reload_page = getPOSTRequest(request,entity,"reload")
            journal = fetchObject(token,entity.journals)
            if not journal:
                return JsonResponse({"status": "error", "message": "Cannot find journal to update"})

            data = request.POST
            result = update_information(request,entity,journal,data)
            if result is not None:
                raise Exception(result)
            else:
                s = "success"
                message = "Journal has been saved"
                mode = "view"
        except Exception as e:
            return JsonResponse({"status": "error","message": "Failed to save journal","error": str(e)}) 
    else:
        token = getGETRequest(request,entity,"token")
        mode = getGETRequest(request,entity,"mode")
        reload_page = getGETRequest(request,entity,"reload")
        journal = fetchObject(token,entity.journals)

    if not journal:
        return JsonResponse({"status": "error", "message": "Cannot find the journal"})

    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","transactions","names","cashflows"])
    offices = getListOffices(request,entity)

    journal_type = journal.journal_type
    status = journal.journal_approved_status

    if journal_type in ["beginning","collection"]:
        book_type = journal_type
    else:
        book_type = "regular"
    books = getListBooks(request,entity,book_type)

    context = {
        "modal_title": journal.journal_jev if journal.journal_jev else journal.journal_particulars,
        "mode": mode,
        "status": status,
        "journal": journal,
        "offices": offices,
        "funds": funds,
        "transactions": transactions,
        "books": books,
        "book_type": book_type,
        "names": names,
        "cashflows": cashflows,
        "token": token,
        "reload":reload_page
    }
    
    html_journal = render_to_string("transaction_panel_new_info_modal.html",context,request)
    return JsonResponse({"html_journal":html_journal,"status":s,"message":message,"reload": reload_page})
    
def update_information(request,entity,journal,data):
    try:
        with transaction.atomic():
            new_date = None
            new_fund = None
            new_book = None
            new_bank = None
            new_cashflow = None
            new_transaction = None
            new_jev = None
            new_ref = ""
            new_check = ""
            new_obr = ""
            new_office = None
            new_name = None
            new_particulars = ""

            date = data.get("date")
            fund = data.get("fund")
            book = data.get("book")
            cashflow = data.get("cash")
            tTransaction = data.get("transaction")
            jev = data.get("jev")
            obr = data.get("obr")
            ref = data.get("ref")
            check = data.get("check")
            office = data.get("office")
            name = data.get("name")
            particulars = data.get("particulars")

            if date:
                new_date = date
            if fund:
                new_fund = fund
            if book:
                book_type = book.strip()
                match book_type:
                    case "general" | "liquidation" | "cash" | "beginning" | "collection":
                        new_book = book_type
                    case _:
                        bank = fetchObject(book_type,entity)
                        if bank:
                            new_book = book_type
                            new_bank = bank.pk

            if cashflow:
                cashflow_type = cashflow.strip()
                if cashflow_type in ["true","True",True]:
                    new_cashflow = "true"
                else:
                    new_cashflow = fetchObject(cashflow_type,entity.cashflows,"token")
            
            if tTransaction:
                new_transaction = tTransaction
            if jev:
                new_jev = jev.strip()
            if ref:
                new_ref = ref.strip()
            if check:
                new_check = check.strip()
            if obr:
                new_obr = obr.strip()
            if office:
                new_office = office
            if name:
                new_name = name.strip()
            if particulars:
                new_particulars = particulars.strip()

            if date:
                try:
                    new_date = datetime.strptime(date, "%Y-%m-%d").date()
                except ValueError:
                    raise Exception(f"Invalid date format: {date}")
            
            journal_fund = fetchObject(new_fund,entity.funds)
            journal_date = new_date
            journal_jev = new_jev
            journal_ref = new_ref
            journal_obr = new_obr
            journal_type = new_book
            journal_bank = fetchObject(new_bank,entity.banks)
            journal_cashflow = new_cashflow
            journal_check = new_check
            journal_office = fetchObject(new_office,entity.offices)
            journal_name = new_name
            journal_particulars = new_particulars
            journal_transaction = fetchObject(new_transaction,entity.transactions)

            if not journal_fund:
                raise Exception("Missing required fields: Fund")
            
            if not journal_date:
                if not journal_type == "beginning":
                    raise Exception("Missing required fields: Date")
            
            if not journal_jev:
                if not journal_type == "beginning":
                    raise Exception("Missing required fields: Journal Entry Number")
            
            if not journal_type:
                raise Exception("Missing required fields: Journal Type")
                        
            if not journal_type in ["general","liquidation","cash","beginning","collection"]:
                if not journal_bank:
                    raise Exception("Missing required fields: Journal Type (Bank)")
            
            check_date = "beginning" if journal.journal_type == "beginning" else journal.journal_date                
            l_checked = allowedModification(request, entity, journal, check_date)
            if l_checked is not True:
                raise Exception(l_checked)
            
            if journal.journal_approved_status == "approved":
                a_checked = permCheck(request, "approved_edit", mode="json")
                if a_checked is not True:
                    raise Exception("Approved journal entries cannot be modified")

            log = create_log(request,entity,"journals","update","",journal,None)
            journal.journal_fund=journal_fund
            journal.journal_date=journal_date
            journal.journal_jev=journal_jev
            journal.journal_ref=journal_ref
            journal.journal_obr=journal_obr
            journal.journal_type=journal_type
            journal.journal_bank=journal_bank
            journal.journal_cashflow=journal_cashflow
            journal.journal_check=journal_check
            journal.journal_office=journal_office
            journal.journal_name=journal_name
            journal.journal_particulars=journal_particulars
            journal.journal_transaction=journal_transaction    
            journal.save()       
            create_log(request,entity,"journals","update","",journal,log)

    except Exception as e:
        return e

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_entries(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    token = request.GET.get("token")
    entry = request.GET.get("entry")
    reload_page = request.GET.get("reload")
    account_js = request.GET.get("account")
    cashflow_js = request.GET.get("cashflow")
    journal = fetchObject(token,entity.journals)
    account = fetchObject(account_js,entity.accounts)

    if not journal:
        return JsonResponse({"status": "error", "message": "Cannot find the journal"})

    journal_type = journal.journal_type
    status = journal.journal_approved_status

    if journal_type in ["beginning","collection"]:
        book_type = journal_type
    else:
        book_type = "regular"
    books = getListBooks(request,entity,book_type)

    if cashflow_js == "undetermined_cashflow":
        cashflow = cashflow_js
    else:
        cashflow = fetchObject(cashflow_js,entity.cashflows)

    entries,other_entries = transaction_entries_helper(entity,journal,account,cashflow,reload_page)
    entry = fetchObject(entry,journal.entries)

    fund = journal.journal_fund
    book = ""
    date = journal.journal_date
    jev = journal.journal_jev
    ref = journal.journal_ref
    check = journal.journal_check
    obr = journal.journal_obr
    name = journal.journal_name
    cashflow = ""
    transaction = journal.journal_transaction
    office = journal.journal_office
    particulars = journal.journal_particulars
    context = {
        "status": status,
        "fund": fund,
        "book": book,
        "date": date,
        "jev": jev,
        "ref": ref,
        "check": check,
        "obr": obr,
        "name": name,
        "cashflow": cashflow,
        "transaction": transaction,
        "office": office,
        "particulars": particulars,
        "token": token,
        "entry_update": entry,
        "entries": entries,
        "other_entries": other_entries,
        "reload": reload_page,
        "journal": journal,
        "entity": entity,
    }
    return render(request, "transaction_panel_entries.html", context)

def transaction_entries_helper(entity,journal,account,cashflow,reload_page):
    entries = []
    other_entries = []
    sub_entries = []
    other_sub_entries = []
    if journal:
        if journal.journal_type == "collection":
            rems = journal.entries.filter(entry_remittance_type__in=["col","dep"]).order_by("entry_remittance_type")
            for r in rems:
                sub_entries = r.entries.exclude(Q(entry_remittance_type="main") & Q(entry_amount_debit__in=[None,0]) & Q(entry_amount_credit__in=[None,0])).order_by("entry_special__special_code","entry_account__account_code","entry_account__account_name","entry_control__code","entry_control__name")
                if sub_entries:
                    if account:
                        sub_entries = sub_entries.filter(entry_account=account)
                    if reload_page == "cashflow":
                        sub_entries = sub_entries.exclude(entry_account__account_type__in=["cash","bank","petty"])
                        if cashflow:
                            if cashflow == "undetermined_cashflow":
                                sub_entries = sub_entries.filter(Q(entry_cashflow__isnull=True) & Q(entry_account__account_cashflow__isnull=True))
                            else:
                                if journal.journal_cashflow == "true":
                                    journal_cashflows = (
                                        sub_entries
                                        .annotate(effective_cashflow=Coalesce("entry_cashflow_id", "entry_account__account_cashflow_id"))
                                        .exclude(effective_cashflow__isnull=True)
                                        .values("effective_cashflow")
                                        .distinct()
                                        .count()
                                    )
                                    has_multiple_cashflows = journal_cashflows > 1
                                    if has_multiple_cashflows:
                                        cashflow_multiple_filter = (Q(entry_cashflow=cashflow) |Q(entry_cashflow__isnull=True, entry_account__account_cashflow=cashflow))
                                        other_sub_entries = sub_entries.exclude(cashflow_multiple_filter)
                                        sub_entries = sub_entries.filter(cashflow_multiple_filter)

                    cashflow = journal.journal_cashflow
                    if not cashflow == "true":
                        cashflow = fetchObject(cashflow,entity.cashflows)
                        for entry in sub_entries:
                            if entry.entry_account.account_type in ["cash","bank","petty"]:
                                continue
                            entry.entry_cashflow = cashflow

                r.label = ""
                if r.entry_remittance_type=="col":
                    r.label = "Collections"
                elif r.entry_remittance_type=="dep":
                    r.label = "Deposits"
                other_entries.append({
                    "rem": r,
                    "items": other_sub_entries,
                })
                entries.append({
                    "rem": r,
                    "items": sub_entries,
                })
        else:
            entries = journal.entries.all().order_by("entry_special__special_code","entry_account__account_code","entry_account__account_name","entry_control__code","entry_control__name")
            if entries:
                if account:
                    entries = entries.filter(entry_account=account)
                if reload_page == "cashflow":
                    entries = entries.exclude(entry_account__account_type__in=["cash","bank","petty"])
                    if cashflow:
                        if cashflow == "undetermined_cashflow":
                            entries = entries.filter(Q(entry_cashflow__isnull=True) & Q(entry_account__account_cashflow__isnull=True))
                        else:
                            if journal.journal_cashflow == "true":
                                journal_cashflows = (
                                    entries
                                    .annotate(effective_cashflow=Coalesce("entry_cashflow_id", "entry_account__account_cashflow_id"))
                                    .exclude(effective_cashflow__isnull=True)
                                    .values("effective_cashflow")
                                    .distinct()
                                    .count()
                                )
                                has_multiple_cashflows = journal_cashflows > 1
                                if has_multiple_cashflows:
                                    cashflow_multiple_filter = (Q(entry_cashflow=cashflow) |Q(entry_cashflow__isnull=True, entry_account__account_cashflow=cashflow))
                                    other_entries = entries.exclude(cashflow_multiple_filter)
                                    entries = entries.filter(cashflow_multiple_filter)

                cashflow = journal.journal_cashflow
                if not cashflow == "true":
                    cashflow = fetchObject(cashflow,entity.cashflows)
                    for entry in entries:
                        if entry.entry_account.account_type in ["cash","bank","petty"]:
                            continue
                        entry.entry_cashflow = cashflow

    return entries,other_entries


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_entry_rem_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    s = None
    message = ""
    mode = "edit"
    if request.method == "POST":
        try:
            p_checked = permCheck(request, "journal_edit", mode="json")
            if p_checked is not True:
                return p_checked
                
            token = request.POST.get("token")
            reload_page = getPOSTRequest(request,entity,"reload")
            entry = fetchObject(token,entity.entries)
            if not entry:
                return JsonResponse({"status": "error", "message": "Cannot find entry to update"})

            data = request.POST
            entry.entry_remittance_name=data["rem_name"]
            entry.entry_remittance_number=data["rem_number"]
            entry.save()
            s = "success"
            message = "Entry has been saved"

        except Exception as e:
            return JsonResponse({"status": "error","message": "Failed to save entry","error": str(e)})   
    else:
        token = getGETRequest(request,entity,"token")

        reload_page = getGETRequest(request,entity,"reload")
        entry = fetchObject(token,entity.entries)

    if not entry:
        return JsonResponse({"status": "error", "message": "Cannot find entry to update"})

    status = entry.entry_journal.journal_approved_status

    context={}
    context.update({
        "mode": mode,
        "status": status,
        "modal_title": entry.entry_journal.journal_jev,
        "entry": entry,
        "token": token,
        "reload": reload_page
    })
    html_entry = render_to_string("transaction_panel_entries_rem_modal.html",context,request)
    return JsonResponse({"html_entry":html_entry,"status":s,"message":message,"reload": reload_page})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_entry_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    s = None
    message = ""
    mode = "edit"
    if request.method == "POST":
        try:
            p_checked = permCheck(request, "journal_edit", mode="json")
            if p_checked is not True:
                return p_checked
                
            token = request.POST.get("token")
            reload_page = getPOSTRequest(request,entity,"reload")
            entry = fetchObject(token,entity.entries)
            if not entry:
                return JsonResponse({"status": "error", "message": "Cannot find entry to update"})

            data = request.POST
            result = update_single_entry(request,entity,entry,data)
            
            l = loading(request,data)
            if l: 
                return JsonResponse({"status":"notice","message":l})
            
            if result is not None:
                raise Exception(result)
            else:
                s = "success"
                message = "Entry has been saved"

        except Exception as e:
            return JsonResponse({"status": "error","message": "Failed to save entry","error": str(e)})   
                   
    else:
        token = getGETRequest(request,entity,"token")

        reload_page = getGETRequest(request,entity,"reload")
        entry = fetchObject(token,entity.entries)

    if not entry:
        return JsonResponse({"status": "error", "message": "Cannot find entry to update"})

    status = entry.entry_journal.journal_approved_status
    cash = entry.entry_journal.journal_cashflow

    accs = getListAccounts(request,entity)

    context={}
    context.update({
        "mode": mode,
        "status": status,
        "modal_title": entry.entry_journal.journal_jev,
        "entry": entry,
        "accs": accs,
        "token": token,
        "reload": reload_page
    })

    html_entry = render_to_string("transaction_panel_entries_modal.html",context,request)
    return JsonResponse({"html_entry":html_entry,"status":s,"message":message,"reload": reload_page})

def update_single_entry(request,entity,entry,data):
    try:
        with transaction.atomic():
            l_checked = allowedModification(request, entity, entry.entry_journal, None)
            if l_checked is not True:
                raise Exception(l_checked)
            if entry.entry_journal.journal_approved_status == "approved":
                a_checked = permCheck(request, "approved_edit", mode="json")
                if a_checked is not True:
                    raise Exception("Approved journal entries cannot be modified")
            if entry.entry_remittance_type in ["col","dep","main"]:
                raise Exception("Entry cannot be modified")
            
            account = fetchObject(data.get("account"),entity.accounts)
            cashflow = fetchObject(data.get("cashflow_name"),entity.cashflows)
            bank = fetchObject(data.get("bank_name"),entity.banks)
            tax = fetchObject(data.get("tax_name"),entity.taxes)
            tax_name = data.get("tax_subsidiary_name") if tax else ""
            prior = fetchObject(data.get("prior_name"),entity.accounts)
            prior_jev = fetchObject(data.get("prior_jev"),entity.journals)
            prior_particulars = data.get("prior_particulars")

            debit = entry.entry_amount_debit
            credit = entry.entry_amount_credit
            
            control = fetchObject(data.get("control_name"),entity.fields)
            c_type = data.get("control_type")
            c_part = data.get("control_particulars") or ""
            c_quantity = data.get("control_quantity") or 0
            c_life = data.get("control_life") or 0
            account_type = account.account_type

            err, control_type, control_particulars, control_quantity, control_life = helper_control_validation(request,entity,account,account_type,control,c_type,c_part,c_quantity,c_life,debit,credit,bank,tax,tax_name,prior,prior_jev)
            if err:
                raise Exception(err)
            journal = entry.entry_journal
            log = create_log(request,entity,"journals","update","",journal,None)
            entry.entry_account=account
            entry.entry_cashflow=cashflow
            entry.entry_bank=bank
            entry.entry_tax=tax
            entry.entry_prior=prior
            entry.entry_prior_jev=prior_jev
            entry.entry_prior_particulars=prior_particulars

            entry.entry_control=control
            entry.entry_control_type=control_type
            entry.entry_control_particulars=control_particulars
            entry.entry_control_quantity=control_quantity
            entry.entry_control_life=control_life

            entry.entry_tax_name=tax_name
            entry.save()
            create_log(request,entity,"journals","update","",journal,log)
    except Exception as e:
        raise Exception(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_add_regular")
def transaction_regular(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_template = transaction_template(request)
        return JsonResponse({"html_template": html_template})

    books = getListBooks(request,entity,"regular")
    breadcrumbs = updateBreadcrumbs(request, "Disbursement and General Transactions", url=reverse('transaction_regular'))
    context = {
        "mode": "new",
        "data_type": "new_regular",
        "book_type": "regular",
        "books": books,
        "new": "Disbursements and Regular Transactions",
        "breadcrumbs": breadcrumbs,
        "year": now().year,
    }

    context.update(transaction_new_helper(request,entity))
    return render(request, "transaction_panel_view.html", context)
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("setup_beginning_add")
def transaction_beginning(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_template = transaction_template(request)
        return JsonResponse({"html_template": html_template})

    books = getListBooks(request,entity,"beginning")
    breadcrumbs = updateBreadcrumbs(request, "Beginning Balance", url=reverse('transaction_beginning'))
    context = {
        "mode": "new",
        "data_type": "new_beginning",
        "book_type": "beginning",
        "books": books,
        "new": "Beginning Balance",
        "breadcrumbs": breadcrumbs,
        "year": now().year,
    }
    context.update(transaction_new_helper(request,entity))
    return render(request, "transaction_panel_view.html", context)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_add_collection")
def transaction_collection(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_template = transaction_template(request)
        return JsonResponse({"html_template": html_template})
    
    books = getListBooks(request,entity,"collection")
    breadcrumbs = updateBreadcrumbs(request, "Collections and Deposits", url=reverse('transaction_collection'))
    context = {
        "mode": "new",
        "data_type": "new_collection",
        "book_type": "collection",
        "books": books,
        "new": "Collections and Deposits",
        "breadcrumbs": breadcrumbs,
        "year": now().year,
    }
    context.update(transaction_new_helper(request,entity))
    return render(request, "transaction_panel_view.html", context)


def transaction_new_helper(request,entity):
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","specials","accounts","accounts_cash","accounts_bank","transactions","names","budgets","cashflows"])
    documents = getListAttachments(request,entity)
    accounts_field = getListFieldAccounts(request,entity)
    offices = getListOffices(request,entity)
    form_save = reverse("transaction_save")
    
    entry_forms = {}
    entry_rows = []
    
    entry_forms_budget = {}
    entry_rows_budget = []

    context = {
        "form_save": form_save,
        "entry_rows_budget_json": json.dumps(entry_rows_budget),
        "entry_forms_budget_json": json.dumps(entry_forms_budget),
        "entity": entity,
        "offices": offices,
        "funds": funds,
        "specials": specials,
        "accounts": accounts,
        "accounts_cash": accounts_cash,
        "accounts_bank": accounts_bank,
        "accounts_field":accounts_field,
        "transactions": transactions,
        "names": names,
        "cashflows": cashflows,
        "tax_names": names,
        "budgets": budgets,
        "documents": documents,
        "preparer": request.user.profile.fullname,
    }
    
    return context


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_get(request,journal_token,mode="view"):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    status = None
    message = ""
    if request.method == "POST":
        try:
            p_checked = permCheck(request, "journal_edit", mode="json")
            if p_checked is not True:
                return p_checked
            
            data = json.loads(request.POST.get("payload", "{}"))
            l = loading(request,data)
            if l: 
                return JsonResponse({"status":"notice","message":l})
            result = transaction_save_helper(request,entity,journal_token,data)
            if result is not None:
                raise Exception(result)
            else:
                status = "success"
                message = "Journal has been saved"
        except Exception as e:
            return JsonResponse({"status": "error","message": "Failed to save journal entry","error": str(e)})   
    
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","specials","accounts","accounts_cash","accounts_bank","transactions","names","budgets","cashflows"])
    documents = getListAttachments(request,entity)
    accounts_field = getListFieldAccounts(request,entity)
    offices = getListOffices(request,entity)

    journal_jev = fetchObject(journal_token,entity.journals,"journal_jev")
    journal_type = fetchObject(journal_token,entity.journals,"journal_type")
    journal_particulars = fetchObject(journal_token,entity.journals,"journal_particulars")


    if journal_type in ["beginning","collection"]:
        book_type = journal_type
    else:
        book_type = "regular"
    books = getListBooks(request,entity,book_type)

    context = {"token": journal_token,
                "offices": offices,
                "funds": funds,
                "transactions": transactions,
                "books": books,
                "names": names,
                "cashflows": cashflows,
                "documents": documents,
                "accounts_field":accounts_field,
               }
    context.update(transaction_get_helper(request,entity,journal_token,mode))
    context.update(transaction_budget_get_helper(request,entity,journal_token,"view"))
    context.update(transaction_attachment_get_helper(request,entity,journal_token,"view"))

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_journal = render_to_string("transaction_panel_new_info.html", context, request=request)
        html_entry = render_to_string("transaction_panel_new_entry.html", context, request=request)
        html_template = transaction_template(request) 
        return JsonResponse({"html_journal": html_journal, "html_entry": html_entry, "html_template": html_template, "status": status, "message": message})

    breadcrumbs = updateBreadcrumbs(request, journal_jev or journal_particulars, url=reverse('transaction_get',args=[journal_token,"view"]))
    context.update({
        "book_type": book_type,
        "specials": specials,
        "accounts": accounts,
        "accounts_cash": accounts_cash,
        "accounts_bank": accounts_bank,
        "budgets": budgets,
        "breadcrumbs": breadcrumbs,
        "year": now().year
        })
    return render(request, "transaction_panel_view.html", context)

import time
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_get_data(request,edit="transaction"):
    start_time = time.perf_counter()
    t = start_time
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    print(f"resolveEntity: {time.perf_counter()-t:.4f}s")
    t = time.perf_counter()
    if edit == "transaction":
        journal_token = request.GET.get("token")
        journal = fetchObject(journal_token,entity.journals)

        print(f"fetch journal: {time.perf_counter()-t:.4f}s")
        t = time.perf_counter()
        entry_types = {}
        entry_forms = {}
        entry_rows = []
        if journal:
            j_date = journal.journal_date
            j_fund = journal.journal_fund_id
            j_book = journal.journal_type
            j_jev = journal.journal_jev
            j_ref = journal.journal_ref
            j_check = journal.journal_check
            j_cash = journal.journal_cashflow
            j_name = journal.journal_name
            j_particulars = journal.journal_particulars
            j_transaction = fetchObject(journal.journal_transaction_id,entity.transactions,"token")
            j_office = fetchObject(journal.journal_office_id,entity.offices,"token")

            entry_forms = {
                    "date": str(j_date or ""),
                    "fund": str(j_fund or ""),
                    "book": j_book or "",
                    "transaction": str(j_transaction or ""),
                    "jev": j_jev or "",
                    "ref": j_ref or "",
                    "check": j_check or "",
                    "cash": str(j_cash or ""),
                    "office": str(j_office or ""),
                    "name": j_name or "",
                    "particulars": j_particulars or "",
                }

            entries = journal.entries.all().order_by("entry_special__special_code","entry_account__account_code","entry_control__code","entry_control__name")
            account_ids=set()
            
            for e in entries:
                if e.entry_remittance_type == "main":
                    continue
                cashflow = str(e.entry_cashflow_id or "")
                if not cashflow:
                    cashflow = str(e.entry_account.account_cashflow_id)
                row = {
                    "id": str(e.token),
                    
                    "special": str(e.entry_special_id or ""),
                    "account": str(e.entry_account_id or ""),
                    "cashflow_name": cashflow,
                    "bank_name": str(e.entry_bank_id or ""),
                    "tax_name": str(e.entry_tax_id or ""),
                    "tax_subsidiary_name": e.entry_tax_name,

                    "debitAmount": str(e.entry_amount_debit or ""),
                    "debitFormula": e.entry_amount_debit_formula or "",
                    "creditAmount": str(e.entry_amount_credit or ""),
                    "creditFormula": e.entry_amount_credit_formula or "",

                    "prior_name": str(e.entry_prior_id or ""),
                    "prior_jev": str(e.entry_prior_jev_id or ""),
                    "prior_particulars": e.entry_prior_particulars,

                    "control_name": str(e.entry_control_id or ""),
                    "control_type": e.entry_control_type,
                    "control_particulars": e.entry_control_particulars,
                    "control_quantity": e.entry_control_quantity,
                    "control_life": e.entry_control_life,
                    
                    "account_type": str(e.entry_account.account_type or ""),
                }

                if journal.journal_type == "collection":
                    if e.entry_remittance_type == "dep" or e.entry_remittance_type == "col":
                        row["isRem"] = True
                        row["rem_id"] = str(e.entry_remittance_id or "")
                        row["rem_rem"] = e.entry_remittance_type
                        row["rem_type"] = ""
                        row["rem_number"] = e.entry_remittance_number
                        row["rem_name"] = e.entry_remittance_name
                    else:
                        row["isRem"] = False
                        row["rem_id"] = str(e.entry_remittance.token) if e.entry_remittance else None
                        row["rem_rem"] = ""
                        row["rem_type"] = e.entry_remittance.entry_remittance_type if e.entry_remittance else ""
                        row["rem_number"] = ""
                        row["rem_name"] = ""
                else:
                    row["isRem"] = ""
                    row["rem_id"] = ""
                    row["rem_rem"] = ""
                    row["rem_type"] = ""
                    row["rem_number"] = ""
                    row["rem_name"] = ""

                entry_rows.append(row)

                account_ids.add(str(e.entry_account_id))
            cash = journal.journal_cashflow
            status = journal.journal_approved_status
            banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others = get_account_type_helper(request,entity)
            for eid in account_ids:
                entry_context = get_account_type_data(request, entity, eid, "edit", status, cash, banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others)
                entry_types[eid] = render_to_string(
                    "transaction_panel_rows_items.html",
                    entry_context,
                    request=request
                )
    return JsonResponse({
        "entry_types": entry_types,
        "entry_rows": entry_rows,
        "entry_forms": entry_forms,
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_entries_multi(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        data = json.loads(request.body.decode("utf-8"))
        rows = data.get("rows", [])
        rem = data.get("rem","")
        errors = []
        entry_rows = []
        for idx, row in enumerate(rows):
            logger = {
                "row": idx,
                "status": "failed",
                "message": "",
            }
            try:
                special = entity.specials.filter(special_code=safeGet(row,0).strip()).first()
                account = entity.accounts.filter(account_code=safeGet(row,1).strip()).first()
                cashflow = entity.cashflows.filter(cashflow_code=safeGet(row,2).strip()).first()
                bank = entity.banks.filter(bank_code=safeGet(row,3).strip()).first()
                tax = entity.taxes.filter(tax_code=safeGet(row,4).strip()).first()
                tax_subsidiary = safeGet(row,5).strip()
                prior = entity.accounts.filter(account_code=safeGet(row,6).strip()).first()
                prior_jev = entity.journals.filter(journal_jev=safeGet(row,7).strip()).first()
                control = ""
                control_type = ""
                control_quantity = ""
                control_life = ""
                if account:
                    acc_type = account.account_type
                    control = entity.fields.filter(Q(code=safeGet(row,8).strip()) & (Q(account=account) | Q(account=account.account_parent))).first()
                    if acc_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                        acc_type = account.account_parent.account_type
                        control_life = safeGet(row,11).strip()
                    if acc_type == "subsidiary":
                        control_type = ""
                        control_quantity = ""
                    elif acc_type == "inventory":
                        control_type = ""
                        control_quantity = safeGet(row,10).strip()
                    elif acc_type in ["property","property_inv","intangible","bio","progress","others"]:
                        control_type = safeGet(row,9).strip() if safeGet(row,9).strip() in ["recognition","derecognition","subsequent"] else ""
                        control_quantity = safeGet(row,10).strip()
                control_particulars = safeGet(row,12)
                debit = decimalGet(safeGet(row,13))
                credit = decimalGet(safeGet(row,14))
                if debit == 0: debit = ""
                if credit == 0: credit = ""

                if rem == "x": rem = ""
                entry_rows.append({
                    "special": str(special.token) if special else "",
                    "account": str(account.token) if account else "",
                    "cashflow_name": str(cashflow.token) if cashflow else "",
                    "bank_name": str(bank.token) if bank else "",
                    "tax_name": str(tax.token) if tax else "",
                    "tax_subsidiary_name": tax_subsidiary,
                    "debitAmount": debit,
                    "creditAmount": credit,
                    "prior_name": str(prior.token) if prior else "",
                    "prior_jev": str(prior_jev.token) if prior_jev else "",
                    "prior_particulars": control_particulars,
                    "control_name": str(control.token) if control else "",
                    "control_type": control_type,
                    "control_quantity": control_quantity, 
                    "control_life": control_life,
                    "control_particulars": control_particulars,
                    "rem": rem,
                })

            except Exception as e:
                logger["message"] = str(e)
                errors.append(logger)
                continue
        return JsonResponse({"entry_rows": entry_rows, "status": "notice", "message": "Please wait while adding entries", "error":errors})
    except Exception as e:
        return JsonResponse({"status": "error", "message": "Failed to add entries","error": str(e)})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_save(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    status = None
    message = ""
    if request.method == "POST":
        try:
            data = json.loads(request.POST.get("payload", "{}"))
            l = loading(request,data)
            if l: 
                return JsonResponse({"status":"notice","message":l})
            result = transaction_save_helper(request,entity,None,data,True)
            if result is not None:
                raise Exception(result)
            else:
                status = "success"
                message = "Journal has been saved"
        except Exception as e:
            return JsonResponse({"status": "error","message": "Failed to save journal entry","error": str(e)})   
    
    return JsonResponse({"status": status,"message": message,"new": True})   

def loading(request,data):
    entriesLoading = data.get("entriesLoading", False)
    if not entriesLoading in ["false","False",False]:
        return "Please wait, entries still loading."
    budgetLoading = data.get("budgetLoading", False)
    if not budgetLoading in ["false","False",False]:
        return "Please wait, budget entries still loading."
    attachmentLoading = data.get("attachmentLoading", False)
    if not attachmentLoading in ["false","False",False]:
        return "Please wait, attachment entries still loading."
    return None
                    
def transaction_save_helper(request,entity,journal_token,data,new=False):
    form_data  = data.get("form", {})
    entry_data = data.get("entries", [])
    form_type = form_transaction_new(form_data)
    if form_type.is_valid():
        try:
            journal_type = form_type.cleaned_data["book"]

            if journal_type:
                balanced = balance(entry_data)

                if journal_type == "collection":
                    if new:
                        p_checked = permCheck(request, "journal_add_collection", mode="json")
                        if p_checked is not True:
                            return p_checked
                    form = form_transaction_collection_new(form_data)
                    if not form.is_valid():
                        raise Exception("Saving Failed")
                    transaction_helper(request,entity,journal_token,form,entry_data,data,new)
                elif journal_type == "beginning":
                    if new:
                        p_checked = permCheck(request, "setup_beginning_add", mode="json")
                        if p_checked is not True:
                            return p_checked
                    if not balanced:
                        raise Exception("Entries are not balanced")
                    form = form_transaction_beginning_new(form_data)
                    if not form.is_valid():
                        raise Exception("Saving Failed")
                    transaction_helper(request,entity,journal_token,form,entry_data,data,new)
                else:
                    if new:
                        p_checked = permCheck(request, "journal_add_regular", mode="json")
                        if p_checked is not True:
                            return p_checked
                    if not balanced:
                        raise Exception("Entries are not balanced")
                    form = form_transaction_regular_new(form_data)
                    if not form.is_valid():
                        raise Exception("Saving Failed")
                    transaction_helper(request,entity,journal_token,form,entry_data,data,new)
        except Exception as e:
            raise Exception(e)

def transaction_get_helper(request,entity,journal_token,mode="view"):
    journal = fetchObject(journal_token,entity.journals)
  
    if mode == "view":
        form_view = reverse("transaction_get",args=[journal_token,"edit"])
    elif mode == "edit":
        form_view = reverse("transaction_get",args=[journal_token,"view"])
    else:
        form_view = ""

    j_jev = None
    j_status = None
    j_preparer = None
    j_approver = None
    entries = None
    if journal:
        summarized = JournalEntry(request,entity).process(journal)
        match journal.journal_type:
            case "beginning":
                book_type = "beginning"
            case "collection":
                book_type = "collection"
            case _:
                book_type = "regular"

        j_jev = journal.journal_jev
        j_particulars = journal.journal_particulars
        j_preparer = journal.journal_creator.fullname
        j_status = journal.journal_approved_status
        if j_status == "approved":
            j_approver = journal.journal_approver.fullname
        if journal.journal_type == "collection":
            rems = journal.entries.filter(entry_remittance_type__in=["col","dep"]).order_by("entry_remittance_type")
            entries = []
            for r in rems:
                sub_entries = r.entries.exclude(Q(entry_remittance_type="main") & Q(entry_amount_debit__in=[None,0]) & Q(entry_amount_credit__in=[None,0])).order_by("entry_special__special_code","entry_account__account_code","entry_control__code","entry_control__name")
                r.label = ""
                if r.entry_remittance_type=="col":
                    r.label = "Collections"
                elif r.entry_remittance_type=="dep":
                    r.label = "Deposits"
                entries.append({
                    "rem": r,
                    "items": sub_entries,
                })
        else:
            entries = journal.entries.all().order_by("entry_special__special_code","entry_account__account_code","entry_account__account_name","entry_control__code","entry_control__name")

    context = {
        "mode": mode,
        "journal": journal,
        "status": j_status,
        "form_view": form_view,
        "book_type": book_type,
        "data_type": book_type,
        "entries": entries,
        "summarized": summarized,
        "entity": entity,
        "new": j_jev if j_jev else j_particulars,
        "preparer": j_preparer,
        "approver": j_approver,
        "reload": 'transaction'
    }

    return context 

def transaction_helper(request,entity,journal_token,form,entry_data,data,new):
    try:
        with transaction.atomic():
            main_cleaned = form.cleaned_data
            new_date = None
            new_fund = None
            new_book = None
            new_bank = None
            new_cashflow = None
            new_transaction = None
            new_jev = None
            new_ref = ""
            new_check = ""
            new_obr = ""
            new_office = None
            new_name = None
            new_particulars = ""
            new_import = None

            for key, value in main_cleaned.items():
                match key:
                    case "date":
                        if value:
                            new_date = value
                    case "fund":
                        if value:
                            new_fund = value
                    case "book":
                        if value:
                            book_type = value.strip()
                            match book_type:
                                case "general" | "liquidation" | "cash" | "beginning" | "collection":
                                    new_book = book_type
                                case _:
                                    bank = fetchObject(book_type,entity)
                                    if bank:
                                        new_book = book_type
                                        new_bank = bank.pk
                    case "cash":
                        if value:
                            cashflow_type = value.strip()
                            if cashflow_type in ["true","True",True]:
                                new_cashflow = "true"
                            else:
                                new_cashflow = fetchObject(cashflow_type,entity.cashflows,"token")
                    case "transaction":
                        if value:
                            new_transaction = value
                    case "jev":
                        if value:
                            new_jev = value.strip()
                    case "ref":
                        if value:
                            new_ref = value.strip()
                    case "check":
                        if value:
                            new_check = value.strip()
                    case "obr":
                        if value:
                            new_obr = value.strip()
                    case "office":
                        if value:
                            new_office = value
                    case "name":
                        if value:
                            new_name = value.strip()
                    case "particulars":
                        if value:
                            new_particulars = value.strip()
                    case "imported":
                        if value:
                            new_import = value.strip()

            journal_fund = fetchObject(new_fund,entity.funds)
            journal_date = new_date
            journal_jev = new_jev
            journal_ref = new_ref
            journal_type = new_book
            journal_bank = fetchObject(new_bank,entity.banks)
            journal_cashflow = new_cashflow
            journal_check = new_check
            journal_obr = new_obr
            journal_office = fetchObject(new_office,entity.offices)
            journal_name = new_name
            journal_particulars = new_particulars
            journal_transaction = fetchObject(new_transaction,entity.transactions)
            journal_creator = request.user.profile
            journal_import = new_import

            if not journal_fund:
                raise Exception("Missing required fields: Fund")
            
            if not journal_date:
                if not journal_type == "beginning":
                    raise Exception("Missing required fields: Date")
                        
            if not journal_jev:
                if not journal_type == "beginning":
                    raise Exception("Missing required fields: Journal Entry Number")
            
            if not journal_type:
                raise Exception("Missing required fields: Journal Type")
                        
            if not journal_type in ["general","liquidation","cash","beginning","collection"]:
                if not journal_bank:
                    raise Exception("Missing required fields: Journal Type (Bank)")
                
            if journal_import:
                if journal_type == "beginning":
                    existed = entity.journals.filter(journal_import=journal_import).exists()
                else:
                    existed = entity.journals.filter(journal_import=journal_import,journal_date__year=journal_date.year).exists()
                if existed:
                    raise Exception("Imported journal already existed")
            
            
            journal = fetchObject(journal_token,entity.journals)
            if journal:
                check_date = "beginning" if journal.journal_type == "beginning" else journal.journal_date                
            else:
                check_date = journal_date
            l_checked = allowedModification(request, entity, journal, check_date)
            if l_checked is not True:
                raise Exception(l_checked)
            
            if journal:
                log = create_log(request,entity,"journals","update","",journal,None)
                if journal.journal_approved_status == "approved":
                    a_checked = permCheck(request, "approved_edit", mode="json")
                    if a_checked is not True:
                        raise Exception("Approved journal entries cannot be modified")
                journal.journal_fund=journal_fund
                journal.journal_date=journal_date
                journal.journal_jev=journal_jev
                journal.journal_ref=journal_ref
                journal.journal_type=journal_type
                journal.journal_bank=journal_bank
                journal.journal_cashflow=journal_cashflow
                journal.journal_check=journal_check
                journal.journal_obr=journal_obr
                journal.journal_office=journal_office
                journal.journal_name=journal_name
                journal.journal_particulars=journal_particulars
                journal.journal_transaction=journal_transaction      
                journal.save()      
                message = helper_entry(request,entity,journal,entry_data)   
                create_log(request,entity,"journals","update","",journal,log)
            else:
                journal = entity.journals.create(
                    journal_fund=journal_fund,
                    journal_date=journal_date,
                    journal_jev=journal_jev,
                    journal_ref=journal_ref,
                    journal_type=journal_type,
                    journal_bank=journal_bank,
                    journal_cashflow=journal_cashflow,
                    journal_check=journal_check,
                    journal_obr=journal_obr,
                    journal_office=journal_office,
                    journal_name=journal_name,
                    journal_particulars=journal_particulars,
                    journal_transaction=journal_transaction,
                    journal_creator=journal_creator,
                    journal_import=journal_import,
                    entity_id=request.entity.token
                )
                message = helper_entry(request,entity,journal,entry_data)
                try:
                    result = None
                    entry_data2 = data.get("entries_budget", [])
                    if len(entry_data2) > 0:
                        p_checked = permCheck(request, "budget_entries_add", mode="json")
                        if p_checked is not True:
                            return p_checked
                        result = transaction_budget_save_helper(request,entity,journal.token,data)

                    result2 = None
                    entry_data3 = data.get("entries_attachment", [])
                    if len(entry_data3) > 0:
                        p_checked = permCheck(request, "supporting_add", mode="json")
                        if p_checked is not True:
                            return p_checked
                        result2 = transaction_attachment_save_helper(request,entity,journal.token,data)

                    if not result and not result2:
                        return result
                    
                except Exception as e:
                    raise Exception(e)
                
                create_log(request,entity,"journals","add","",journal)
            
            if message:
                raise Exception(message)
    except Exception as e:
        raise Exception(e)

def helper_entry(request,entity,journal,entry_data):
    try:
        updated_entries = []
        existing_entries = list(entity.entries.filter(entry_journal=journal))

        collection_rows = {}

        if journal.journal_type == "collection":
            for i, entry_dict in enumerate(entry_data, start=1):
                entry_form = make_entry_form(entry_dict)
                if not entry_form.is_valid():
                    raise Exception(f"Entry {i} has errors: {entry_form.errors}")
                
                entry_cleaned = entry_form.cleaned_data
                isRem = entry_cleaned.get("isRem")

                if isRem == "False":
                    continue

                e_id = entry_cleaned.get("id")
                entry = None
                if e_id and not str(e_id).startswith(("row_","col_","dep_")):
                    updated_entries.append(e_id)
                    entry = fetchObject(e_id,entity.entries)
                
                entry_id = helper_entry_save(request,entity,journal,entry,entry_cleaned,"remittance",collection_rows,e_id)

                collection_rows[str(e_id)] = str(entry_id.token)
        
        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")
        collection_main = defaultdict(lambda: defaultdict(lambda: {"debit": 0, "credit": 0}))
        for i, entry_dict in enumerate(entry_data, start=1):
            entry_form = make_entry_form(entry_dict)
            if not entry_form.is_valid():
                errors = {
                    field: [str(msg) for msg in messages]
                    for field, messages in entry_form.errors.items()
                }
                raise Exception(f"Entry {i} has errors: {errors}")
            
            entry_cleaned = entry_form.cleaned_data
            isRem = entry_cleaned.get("isRem")
            
            if isRem == "True":
                continue

            e_id = entry_cleaned.get("id")
            entry = None
            if e_id and not str(e_id).startswith(("row_","col_","dep_")):
                updated_entries.append(e_id)
                entry = fetchObject(e_id,entity.entries)

            entry_id = helper_entry_save(request,entity,journal,entry,entry_cleaned,"regular",collection_rows,e_id)

            total_debit += entry_id.entry_amount_debit
            total_credit += entry_id.entry_amount_credit

            if journal.journal_type == "collection":
                rem = entry_id.entry_remittance_id
                spec = entry_id.entry_special_id
                collection_main[rem][spec]["debit"] += entry_id.entry_amount_credit
                collection_main[rem][spec]["credit"] += entry_id.entry_amount_debit

        for rem, specials in collection_main.items():
            for spec, amounts in specials.items():
                debit = 0; credit = 0
                net = amounts["debit"] - amounts["credit"]
                if net >= 0:
                    debit = net
                else:
                    credit = abs(net)
                entry_main = helper_entry_save_2(request,entity,journal,rem,spec,debit,credit)

                total_debit += entry_main.entry_amount_debit
                total_credit += entry_main.entry_amount_credit

        if total_debit != total_credit:
            raise Exception(f"Entries are not balanced")
            
        for entries in existing_entries:
            if str(entries.token) not in updated_entries:
                entries.delete()
    except Exception as e:
        raise Exception(e)

def helper_entry_save_2(request,entity,journal,rem_id,spec,debit,credit):
    try:
        rem = fetchObject(rem_id,entity.entries)
        if not rem:
            raise Exception("Missing remittance or deposit fields")
        account = fetchObject(rem.entry_account_id,entity.accounts)
        bank = fetchObject(rem.entry_bank_id,entity.banks)

        special = fetchObject(spec,entity.specials)

        entry = entity.entries.create(
                entry_journal=journal,
                entry_special=special,
                entry_account=account,
                entry_cashflow=None,
                entry_bank=bank,
                entry_tax=None,
                entry_prior=None,
                entry_prior_jev=None,
                entry_prior_particulars = None,

                entry_amount_debit=debit,
                entry_amount_credit=credit,
                entry_amount_debit_formula=None,
                entry_amount_credit_formula=None,

                entry_remittance=rem,
                entry_remittance_type="main",
                entry_remittance_number=None,
                entry_remittance_name=None,

                entry_control=None,
                entry_control_type=None,
                entry_control_particulars="",
                entry_control_quantity=0,
                entry_control_life="",

                entry_tax_name=None,

                entity_id=request.entity.token
            )
        return entry
    except Exception as e:
        raise Exception(e)

def helper_entry_save(request,entity,journal,entry,entry_cleaned,type,collection_rows,i):
    try:
        account = fetchObject(entry_cleaned.get("account"),entity.accounts)
        special = None if type == "remittance" else fetchObject(entry_cleaned.get("special"),entity.specials)

        rem_id = None if type == "remittance" else entry_cleaned.get("rem_id")
        rem_id_get = collection_rows.get(str(rem_id)) if rem_id else None
        rem = fetchObject(rem_id_get,entity.entries) if rem_id_get else None

        rem_type = entry_cleaned.get("rem_rem")
        rem_name = entry_cleaned.get("rem_name")
        rem_number = entry_cleaned.get("rem_number")
        
        if journal.journal_type == "collection":
            if not rem:
                if not rem_type in ["col","dep"]:
                    raise Exception("Missing remittance or deposit fields")
            
        if type == "remittance":
            if not account:
                raise Exception(f"Entry {i} missing account")
        else:
            if not account or not special:
                raise Exception(f"Entry {i} missing account or special account")

        cashflow = fetchObject(entry_cleaned.get("cashflow_name"),entity.cashflows)
        bank = fetchObject(entry_cleaned.get("bank_name"),entity.banks)
        tax = fetchObject(entry_cleaned.get("tax_name"),entity.taxes)
        tax_name = entry_cleaned.get("tax_subsidiary_name") if tax else ""
        prior = fetchObject(entry_cleaned.get("prior_name"),entity.accounts)
        prior_jev = fetchObject(entry_cleaned.get("prior_jev"),entity.journals)
        prior_particulars = entry_cleaned.get("prior_particulars")
        
        debit = Decimal(str(entry_cleaned.get("debit") or 0))
        credit = Decimal(str(entry_cleaned.get("credit") or 0))

        if debit < 0 or credit < 0:
            raise Exception(f"Entry {i} debits and credits do not allow negative amounts")
        
        debit_formula = entry_cleaned.get("debitFormula")
        credit_formula = entry_cleaned.get("creditFormula")

        control = fetchObject(entry_cleaned.get("control_name"),entity.fields)
        c_type = entry_cleaned.get("control_type")
        c_part = entry_cleaned.get("control_particulars") or ""
        c_quantity = entry_cleaned.get("control_quantity") or 0
        c_life = entry_cleaned.get("control_life") or 0
        account_type = account.account_type
        
        err, control_type, control_particulars, control_quantity, control_life = helper_control_validation(request,entity,account,account_type,control,c_type,c_part,c_quantity,c_life,debit,credit,bank,tax,tax_name,prior,prior_jev)
        if err:
            raise Exception(err)

        if entry:
            entry.entry_special=special
            entry.entry_account=account
            entry.entry_cashflow=cashflow
            entry.entry_bank=bank
            entry.entry_tax=tax
            entry.entry_prior=prior
            entry.entry_prior_jev=prior_jev
            entry.entry_prior_particulars=prior_particulars
            entry.entry_amount_debit=debit
            entry.entry_amount_credit=credit
            entry.entry_amount_debit_formula=debit_formula
            entry.entry_amount_credit_formula=credit_formula

            entry.entry_remittance_type=rem_type
            entry.entry_remittance_number=rem_number
            entry.entry_remittance_name=rem_name

            entry.entry_control=control
            entry.entry_control_type=control_type
            entry.entry_control_particulars=control_particulars
            entry.entry_control_quantity=control_quantity
            entry.entry_control_life=control_life

            entry.entry_tax_name=tax_name
            entry.save()
        else:
            entry = entity.entries.create(
                entry_journal=journal,
                entry_special=special,
                entry_account=account,
                entry_cashflow=cashflow,
                entry_bank=bank,
                entry_tax=tax,
                entry_prior=prior,
                entry_prior_jev=prior_jev,
                entry_prior_particulars = prior_particulars,

                entry_amount_debit=debit,
                entry_amount_credit=credit,
                entry_amount_debit_formula=debit_formula,
                entry_amount_credit_formula=credit_formula,

                entry_remittance=rem,
                entry_remittance_type=rem_type,
                entry_remittance_number=rem_number,
                entry_remittance_name=rem_name,

                entry_control=control,
                entry_control_type=control_type,
                entry_control_particulars=control_particulars,
                entry_control_quantity=control_quantity,
                entry_control_life=control_life,

                entry_tax_name=tax_name,

                entity_id=request.entity.token
            )
        return entry
    
    except Exception as e:
        raise Exception(e)

def helper_control_validation(request,entity,account,account_type,control,c_type,c_part,c_quantity,c_life,debit,credit,bank,tax,tax_name,prior,prior_jev):
    control_type = None
    control_particulars = ""
    control_quantity = 0
    control_life = 0
    try:
        if control:
            if account_type in ["property","property_inv","intangible","bio","progress","others"]:
                controls = ["recognition","derecognition","subsequent"]
                control_type = c_type
                if not control_type in controls:
                    control_type = "recognition"
                if control_type == "recognition":
                    if credit > 0:
                        control_type = "subsequent"
                if control_type == "derecognition":
                    if debit > 0:
                        control_type = "subsequent"
            if account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                if account.account_parent != control.account:
                    raise Exception(f"Entry control account not allowed to the selected field")
                if account_type == "contra_dep":
                    if not c_life or c_life == 0:
                        c_life = 1
            control_particulars = c_part or ""
            control_quantity = c_quantity or 0
            control_life = c_life or 0

        if account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
            account_type = account.account_parent.account_type
        if account_type == "bank":
            if not bank:
                raise Exception(f"Entry missing bank information")
        elif account_type == "tax":
            if not tax or not tax_name:
                raise Exception(f"Entry missing tax information")
        elif account_type in ["prior","policy"]:
            if not prior or not prior_jev:
                raise Exception(f"Entry missing prior information")
        
            (books, funds, specials, banks, taxes, accounts, cumulative,
            accounts_cash, accounts_bank, accounts_prior, accounts_policy,
            cashflows, transactions, names, journals, subsidiaries,
            inventories, properties, properties_inv, intangibles, bioassets,
            progress, others, groups, budgets, periods, cutoffs
            ) = getList(request,entity,["accounts_prior","accounts_policy"])
            if account_type == "prior":
                if not accounts_prior.filter(pk=prior.pk).exists():
                    raise Exception(f"Entry missing prior information")
            if account_type == "policy":
                if not accounts_policy.filter(pk=prior.pk).exists():
                    raise Exception(f"Entry missing prior information")
                
        elif account_type in ["subsidiary","inventory","property","property_inv","intangible","bio","progress","others"]:
            if not control:
                raise Exception(f"Entry missing control information")
            (books, funds, specials, banks, taxes, accounts, cumulative,
            accounts_cash, accounts_bank, accounts_prior, accounts_policy,
            cashflows, transactions, names, journals, subsidiaries,
            inventories, properties, properties_inv, intangibles, bioassets,
            progress, others, groups, budgets, periods, cutoffs
            ) = getList(request,entity,["subsidiaries","inventories","properties","properties_inv","intangibles","bioassets","progress","others"])
            if not control.account.account_type == account_type:
                raise Exception(f"Entry invalid control")
            if account_type == "subsidiary":
                if not subsidiaries.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "inventory":
                if not inventories.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "property":
                if not properties.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "property_inv":
                if not properties_inv.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "intangible":
                if not intangibles.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "bio":
                if not bioassets.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "progress":
                if not progress.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")
            if account_type == "others":
                if not others.filter(Q(account_id=account.pk) | Q(account_id=account.account_parent_id)).exists():
                    raise Exception(f"Entry missing control information")

        return None, control_type, control_particulars, control_quantity, control_life
    except Exception as e:
        return e, "","", 0, 0

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_budget_get(request,journal_token,budget_mode="view"):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    status = None
    message = ""
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode("utf-8"))
            l = loading(request,data)
            if l: 
                return JsonResponse({"status":"notice","message":l})
            p_checked = permCheck(request, "budget_entries_edit", mode="json")
            if p_checked is not True:
                return p_checked
            result = transaction_budget_save_helper(request,entity,journal_token,data)
            if result is not None:
                raise Exception(result)
            else:
                message = "Successfuly updated budget entries"
                status = "success"
        except Exception as e:
            message = e
            raise Exception(e)
    
    budget_context = transaction_budget_get_helper(request,entity,journal_token,budget_mode)
    html_budget = render_to_string("transaction_panel_new_budget.html", budget_context, request=request)
    return JsonResponse({"html_budget": html_budget, "status": status, "message": message})

def transaction_budget_save_helper(request,entity,journal_token,data):
    entry_data = data.get("entries_budget", [])
    try:
        with transaction.atomic():
            journal_creator_budget = request.user.profile

            entry_data = data.get("entries_budget", [])
            journal = fetchObject(journal_token,entity.journals)
            if journal:                
                l_checked = allowedModification(request, entity, journal, None)                    
                if l_checked is not True:
                    raise Exception(l_checked)

                log = create_log(request,entity,"budget_entries","update","",journal)
                if journal.journal_approved_status == "approved":
                    a_checked = permCheck(request, "approved_edit", mode="json")
                    if a_checked is not True:
                        raise Exception("Approved journal entries cannot be modified")
                    
                journal.journal_creator_budget = journal_creator_budget
                journal.save()

                updated_entries = []
                existing_entries = list(entity.budget_entries.filter(entry_journal=journal))
                for i, entry_dict in enumerate(entry_data, start=1):
                    entry_form = make_budget_form(entry_dict)
                    if not entry_form.is_valid():
                        errors = {
                            field: [str(msg) for msg in messages]
                            for field, messages in entry_form.errors.items()
                        }
                        raise Exception(f"Entry {i} has errors: {errors}")
                    
                    entry_cleaned = entry_form.cleaned_data
                    e_id = entry_cleaned.get("id")
                    entry = None
                    if e_id and not str(e_id).startswith(("row")):
                        updated_entries.append(e_id)
                        entry = fetchObject(e_id,entity.budget_entries)

                    budget = fetchObject(entry_cleaned.get("budget"),entity.budgets)
                    if not budget:
                        raise Exception(f"Entry {i} missing budget")
                    
                    amount = Decimal(str(entry_cleaned.get("amount") or 0))
                    amountFormula = entry_cleaned.get("amountFormula")
                    if entry:
                        entry.entry_journal = journal
                        entry.entry_budget = budget
                        entry.entry_amount = amount
                        entry.entry_amount_formula = amountFormula
                        entry.save()
                    else:
                        entry = entity.budget_entries.create(
                            entry_journal = journal,
                            entry_budget = budget,
                            entry_amount = amount,
                            entry_amount_formula = amountFormula,
                            entity_id=request.entity.token
                        )
                        
                for entries in existing_entries:
                    if str(entries.token) not in updated_entries:
                        entries.delete()

                create_log(request,entity,"budget_entries","update","",journal,log)
    except Exception as e:
        raise Exception(e)
        
def transaction_budget_get_helper(request,entity,journal_token,budget_mode="view"):
    journal = fetchObject(journal_token,entity.journals)
    budgets = getListBudgets(request,entity)

    if budget_mode == "view":
        budget_view = reverse("transaction_budget_get",args=[journal_token,"edit"])
    elif budget_mode == "edit":
        budget_view = reverse("transaction_budget_get",args=[journal_token,"view"])
    else:
        budget_view = ""

    entry_forms_budget = {}
    entry_rows_budget = []
    j_budget_preparer = None
    if journal:
        j_budget_preparer = journal.journal_creator_budget.fullname if journal.journal_creator_budget else None
        period = getJournalPeriod(request,entity,journal)
        if budgets and period:
            budgets = budgets.filter(budget_period=period) 

        budget_entries = entity.budget_entries.filter(entry_journal=journal)
        for e in budget_entries:
            row = {
                "id": str(e.token),

                "budget": fetchObject(e.entry_budget_id,entity.budgets,"token"),
                "amountAmount": str(e.entry_amount or ""),
                "amountFormula": e.entry_amount_formula or ""
            }

            entry_rows_budget.append(row)

    context = {
        "budget_view": budget_view,
        "budget_mode": budget_mode,
        "entry_rows_budget_json": json.dumps(entry_rows_budget),
        "entry_forms_budget_json": json.dumps(entry_forms_budget),
        "budget_preparer": j_budget_preparer
    }

    return context

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_attachment_get(request,journal_token,attachment_mode="view"):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    status = None
    message = ""
    if request.method == "POST":
        try:
            data = json.loads(request.POST.get("payload", "{}"))
            l = loading(request,data)
            if l: 
                return JsonResponse({"status":"notice","message":l})
            p_checked = permCheck(request, "supporting_edit", mode="json")
            if p_checked is not True:
                return p_checked
            result = transaction_attachment_save_helper(request,entity,journal_token,data)
            if result is not None:
                raise Exception(result)
            else:
                message = "Successfuly updated attachment entries"
                status = "success"
        except Exception as e:
            message = e
            raise Exception(e)
    
    attachment_context = transaction_attachment_get_helper(request,entity,journal_token,attachment_mode)
    html_attachment = render_to_string("transaction_panel_new_attachment.html", attachment_context, request=request)
    return JsonResponse({"html_attachment": html_attachment, "status": status, "message": message})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_attachment_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    document_js = request.GET.get("document")
    result,document,file_data,filename,message = attachment_helper(request,entity,document_js)
    if result == "error":
        return JsonResponse({"status": "error","message": message},status=500)

    response = HttpResponse(file_data)
    response["Content-Disposition"] = (f'inline; filename="{document.entry_filename or filename}"')
    content_type, _ = mimetypes.guess_type(document.entry_filename or filename)
    response["Content-Type"] = content_type or "application/octet-stream"

    return response

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_attachment_view_multi(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    token_js = request.GET.get("token")
    journal = fetchObject(token_js,entity.journals)
    if not journal:
        return JsonResponse({"status": "error", "message": "Journal not found"},status=404)
    attachments = journal.attachments.all()
    if not attachments:
        return JsonResponse({"status": "error", "message": "No attachment file found"},status=404)
    
    documents = []
    for a in attachments:
        result,document,file_data,filename,message = attachment_helper(request,entity,a.token)
        if result == "error":
            continue
    
        content_type, _ = mimetypes.guess_type(document.entry_filename or filename)

        url = (f"{reverse('transaction_attachment')}"f"?document={document.token}")
        documents.append({
            "filename": document.entry_filename or filename,
            "content_type": content_type or "application/octet-stream",
            "url": url,
        })


    if not documents:
        return JsonResponse({"status": "error", "message": "No valid attachment file found"},status=404)

    html = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Attachments</title>
            <style>
                html, body {
                    margin: 0;
                    padding: 0;
                    background: #222;
                }

                .attachment {
                    width: 100%;
                    margin: 0 0 10px;
                    background: white;
                }

                .attachment-title {
                    padding: 10px 15px;
                    font-family: Arial, sans-serif;
                    font-size: 14px;
                    border-bottom: 1px solid #ddd;
                }

                iframe {
                    display: block;
                    width: 100%;
                    height: 100vh;
                    border: 0;
                }

                img {
                    display: block;
                    max-width: 100%;
                    max-height: 100vh;
                    margin: auto;
                }

                .unsupported {
                    padding: 30px;
                    font-family: Arial, sans-serif;
                }
            </style>
        </head>
        <body>
        """
    
    for item in documents:
        filename = escape(item["filename"])
        url = escape(item["url"], quote=True)
        content_type = item["content_type"]

        html += f"""
        <div class="attachment">
            <div class="attachment-title">{filename}</div>
        """

        if content_type == "application/pdf":
            html += f"""
                <iframe src="{url}"></iframe>
            """

        elif content_type.startswith("image/"):
            html += f"""
                <img src="{url}" alt="{filename}">
            """

        else:
            html += f"""
                <div class="unsupported">
                    <a href="{url}" target="_blank">
                        Open {filename}
                    </a>
                </div>
            """

        html += "</div>"

    html += """
    </body>
    </html>
    """

    return HttpResponse(html)

def attachment_helper(request,entity,document_js):
    try:
        document = fetchObject(document_js,entity.attachment_entries)
        if not document:
            raise Exception("Attachment not found")
        
        entry_path = File_storage.find_file(str(document.token))
        if not entry_path:
            raise Exception("Attachment file not found")
        
        entry_path = Path(entry_path)
        if not entry_path.is_file():
            raise Exception("Attachment file does not exist")
        
        token = str(document.token)

        with pyzipper.AESZipFile(entry_path, "r") as zf:
            zf.setpassword(token.encode("utf-8"))

            names = zf.namelist()

            if not names:
                raise Exception("Attachment file does not exist")

            filename = names[0]

            file_data = zf.read(filename)
        return "success",document,file_data,filename,""
    except Exception as e:
        return "error",None,None,None,f"Unable to open attachment: {str(e)}"

def transaction_attachment_get_helper(request,entity,journal_token,attachment_mode="view"):
    journal = fetchObject(journal_token,entity.journals)

    if attachment_mode == "view":
        attachment_view = reverse("transaction_attachment_get",args=[journal_token,"edit"])
    elif attachment_mode == "edit":
        attachment_view = reverse("transaction_attachment_get",args=[journal_token,"view"])
    else:
        attachment_view = ""

    entry_rows_attachment = []
    j_attachment_preparer = None
    if journal:
        j_attachment_preparer = journal.journal_creator_attachment.fullname if journal.journal_creator_attachment else None

        attachment_entries = entity.attachment_entries.filter(entry_journal=journal)
        for e in attachment_entries:
            row = {
                "id": str(e.token),

                "attachment": fetchObject(e.entry_attachment_id,entity.documents,"token"),
                "reference": e.entry_reference or "",
                "filename": e.entry_filename or ""
            }

            entry_rows_attachment.append(row)

    context = {
        "attachment_view": attachment_view,
        "attachment_mode": attachment_mode,
        "entry_rows_attachment_json": json.dumps(entry_rows_attachment),
        "attachment_preparer": j_attachment_preparer
    }
    return context

def transaction_attachment_save_helper(request,entity,journal_token,data):
    entry_data = data.get("entries_attachment", [])
    try:
        with transaction.atomic():
            journal_creator_attachment = request.user.profile
            journal = fetchObject(journal_token,entity.journals)
            if journal:
                l_checked = allowedModification(request, entity, journal, None)
                if l_checked is not True:
                    raise Exception(l_checked)
                            
                log = create_log(request,entity,"attachment_entries","update","",journal)
                if journal.journal_approved_status == "approved":
                    a_checked = permCheck(request, "approved_edit", mode="json")
                    if a_checked is not True:
                        raise Exception("Approved journal entries cannot be modified")

                journal.journal_creator_attachment = journal_creator_attachment
                journal.save()

                updated_entries = []
                existing_entries = list(entity.attachment_entries.filter(entry_journal=journal))
                for i, entry_dict in enumerate(entry_data, start=1):
                    entry_form = make_attachment_form(entry_dict)
                    if not entry_form.is_valid():
                        errors = {
                            field: [str(msg) for msg in messages]
                            for field, messages in entry_form.errors.items()
                        }
                        raise Exception(f"Entry {i} has errors: {errors}")
                    
                    entry_cleaned = entry_form.cleaned_data
                    e_id = entry_cleaned.get("id")
                    entry = None
                    if e_id and not str(e_id).startswith(("row")):
                        updated_entries.append(e_id)
                        entry = fetchObject(e_id,entity.attachment_entries)

                    attachment = fetchObject(entry_cleaned.get("attachment"),entity.documents)
                    if not attachment:
                        raise Exception(f"Entry {i} missing attachment")
                    
                    reference = entry_cleaned.get("reference")
                    filename = entry_cleaned.get("filename")
                    if entry:
                        entry.entry_journal = journal
                        entry.entry_attachment = attachment
                        entry.entry_reference = reference
                        entry.entry_filename = filename
                        entry.save()
                    else:
                        entry = entity.attachment_entries.create(
                            entry_journal = journal,
                            entry_attachment = attachment,
                            entry_reference = reference,
                            entry_filename = filename,
                            entity_id=request.entity.token
                        )
                        
                    uploaded_file = request.FILES.get(f"file_{e_id}")
                    if uploaded_file:
                        attachment_save_helper(request,entry,uploaded_file)
                
                for entries in existing_entries:
                    if str(entries.token) not in updated_entries:
                        entry_path = File_storage.find_file(str(entries.token))
                        if entry_path:
                            entry_path = Path(entry_path)

                            try:
                                if entry_path.is_file():
                                    entry_path.unlink()
                            except OSError as e:
                                raise Exception(f"Unable to delete attachment file "f"{entry_path}: {e}")

                        entries.delete()
                        
                create_log(request,entity,"attachment_entries","update","",journal,log)
    
    except Exception as e:
        raise Exception(e)

def attachment_save_helper(request,entry,uploaded_file):
    if not uploaded_file:
        return None
    
    storage = File_storage.objects.last()
    if storage:
        storage_path = getattr(storage, "address", None)
    else:
        storage_path = None

    if not storage_path:
        storage_path = os.path.join(
            os.environ.get("SERVER_FOLDER", ""),
            "ACCOUNTING",
            "FILES"
        )
    storage_path = Path(storage_path)
    storage_path.mkdir(parents=True,exist_ok=True)

    token = str(entry.token)
    zip_path = storage_path / f"{token}.zip"

    try:
        with pyzipper.AESZipFile(
                zip_path,
                "w",
                compression=pyzipper.ZIP_DEFLATED,
                compresslevel=9
            ) as zf:

            zf.setpassword(token.encode("utf-8"))
            zf.setencryption(pyzipper.WZ_AES,nbits=256)
            zf.writestr(
                uploaded_file.name,
                uploaded_file.read())

    finally:
        uploaded_file.close()

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_edit", mode="json")
def transaction_cashflow_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    reload_page = "cashflow"
    if request.method == 'POST':
        token = getPOSTRequest(request,entity,"token")
        journal = fetchObject(token,entity.journals)
        try:
            with transaction.atomic():
                if not journal:
                    raise Exception("Cannnot find journal entry")
                
                l_checked = allowedModification(request, entity, journal, None)
                if l_checked is not True:
                    raise Exception(l_checked)
                            
                if journal.journal_approved_status == "approved":
                    a_checked = permCheck(request, "approved_edit", mode="json")
                    if a_checked is not True:
                        raise Exception("Approved journal entries cannot be modified")
                
                cashflow_js = request.POST.get("cash")

                if cashflow_js == "true":
                    cashflow = "true"
                else:
                    cashflow = fetchObject(cashflow_js,entity.cashflows,"token")

                if not cashflow:
                    cashflow = ""
                
                log = create_log(request,entity,"cashflow_entries","","update",journal)

                journal.journal_cashflow = cashflow
                journal.save()
                create_log(request,entity,"cashflow_entries","","update",journal,log)

                mode = "view"
                modal = journal.journal_jev
                result = "success"
                message = "Cash flow entry has been saved"
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to update cashflow","error":str(e),"reload":reload_page})
    else:
        token = request.GET.get("token")
        mode = request.GET.get("mode")
        journal = fetchObject(token,entity.journals)
        if journal:
            cashflow = journal.journal_cashflow
            modal = journal.journal_jev
    
    cashflows = entity.cashflows.all()

    context = {
        "modal_title": modal,
        "modal_url": "transaction_cashflow_get",
        "token": token,
        "mode": mode,
        "cashflow": cashflow,
        "cashflows": cashflows,
    }
    html_cashflow = render_to_string("transaction_panel_cashflow_new.html",context,request)
    return JsonResponse({"html_cashflow":html_cashflow,"status":result,"message":message,"reload":reload_page})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_delete", mode="json")
def transaction_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        reload_page = getPOSTRequest(request,entity,"reload")
        token = getPOSTRequest(request,entity,"token")
        journal = fetchObject(token,entity.journals)
        form = form_transaction_delete(journal,request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        try:
            l_checked = allowedModification(request, entity, journal, None)
            if l_checked is not True:
                raise Exception(l_checked)
            if journal.journal_approved_status in ["approved","modify"]:
                return JsonResponse({"status":"error","message": "Failed to remove journal","reload":reload_page})
            name = journal.journal_jev
            journal.delete()
            return JsonResponse({"status":"success","message": f"{name} has been removed","reload":reload_page})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove journal","error": "Journal is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove journal","error":str(e),"reload":reload_page})

    return JsonResponse({"status":"error","message": "Failed to remove journal","reload":reload_page})

def transaction_template(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    status = None
    message = ""
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["specials","accounts","accounts_cash","accounts_bank","budgets"])
    documents = getListAttachments(request,entity)

    context = {
        "specials": specials,
        "accounts": accounts,
        "accounts_cash": accounts_cash,
        "accounts_bank": accounts_bank,
        "budgets": budgets,
        "documents": documents,
    }
    
    html_template = render_to_string("transaction_panel_view_templates.html", context, request=request)
    return html_template
    
@csrf_protect
@login_required
@rate_limit("ALL", "100/m")
def transaction_account_entry_type(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    token = getGETRequest(request,entity,"token")
    entry_js = getGETRequest(request,entity,"entry")
    mode = getGETRequest(request,entity,"mode")

    entry_types = {}
    entry_rows = {}
    
    entry = fetchObject(entry_js,entity.entries)

    if entry:
        e = entry
        if not e.entry_remittance_type in ["main","dep","col"]:
            cashflow = e.entry_cashflow_id
            if not cashflow:
                cashflow = e.entry_account.account_cashflow_id
            row = {
                "id": str(e.token),

                "special": fetchObject(e.entry_special_id,entity.specials,"token"),
                "account": fetchObject(e.entry_account_id,entity.accounts,"token"),
                "cashflow_name": fetchObject(cashflow,entity.cashflows,"token"),
                "bank_name": fetchObject(e.entry_bank_id,entity.banks,"token"),
                "tax_name": fetchObject(e.entry_tax_id,entity.taxes,"token"),
                "tax_subsidiary_name": e.entry_tax_name,

                "debitAmount": str(e.entry_amount_debit or ""),
                "debitFormula": e.entry_amount_debit_formula or "",
                "creditAmount": str(e.entry_amount_credit or ""),
                "creditFormula": e.entry_amount_credit_formula or "",

                "prior_name": fetchObject(e.entry_prior_id,entity.accounts,"token"),
                "prior_jev": fetchObject(e.entry_prior_jev_id,entity.journals,"token"),
                "prior_particulars": e.entry_prior_particulars,

                "control_name": fetchObject(e.entry_control_id,entity.fields,"token"),
                "control_type": e.entry_control_type,
                "control_particulars": e.entry_control_particulars,
                "control_quantity": e.entry_control_quantity,
                "control_life": e.entry_control_life,
                
                "account_type": fetchObject(e.entry_account_id,entity.accounts,"account_type"),
            }

            if e.entry_journal.journal_type == "collection":
                if e.entry_remittance_type == "dep" or e.entry_remittance_type == "col":
                    pass
                else:
                    row["isRem"] = False
                    row["rem_id"] = str(e.entry_remittance.token) if e.entry_remittance else None
                    row["rem_rem"] = ""
                    row["rem_type"] = e.entry_remittance.entry_remittance_type if e.entry_remittance else ""
                    row["rem_number"] = ""
                    row["rem_name"] = ""
            else:
                row["isRem"] = ""
                row["rem_id"] = ""
                row["rem_rem"] = ""
                row["rem_type"] = ""
                row["rem_number"] = ""
                row["rem_name"] = ""
            entry_rows = row
        cash = entry.entry_journal.journal_cashflow
        status = entry.entry_journal.journal_approved_status
        
    eid = fetchObject(token,entity.accounts,"token")

    if eid:
        banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others = get_account_type_helper(request,entity)
        entry_context = get_account_type_data(request, entity, token, mode, status, cash, banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others)
        entry_types[eid] = render_to_string(
            "transaction_panel_rows_items.html",
            entry_context,
            request=request
        )
        entry_rows["account"] = eid
    return JsonResponse({
        "entry_types": entry_types,
        "entry_rows": entry_rows
    })

@csrf_protect
@login_required
@rate_limit("ALL", "100/m")
def transaction_account_type(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    token = getGETRequest(request,entity,"token")
    mode = getGETRequest(request,entity,"mode")
    status = getGETRequest(request,entity,"status")
    cash = getGETRequest(request,entity,"cash")

    banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others = get_account_type_helper(request,entity)
    context = get_account_type_data(request, entity, token, mode, status, cash, banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others)

    return render(request, "transaction_panel_rows_items.html",context)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_account_type_multi(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    data = json.loads(request.body)

    tokens = [x for x in data.get("tokens", []) if x]
    mode = data.get("mode", "")
    status = data.get("status", "")
    cash = data.get("cash", False)
    result = {}

    banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others = get_account_type_helper(request,entity)
    for token in tokens:
        context = get_account_type_data(request, entity, token, mode, status, cash, banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others)

        result[token] = render_to_string(
            "transaction_panel_rows_items.html",
            context,
            request=request
        )

    return JsonResponse(result)
        
def get_account_type_helper(request, entity):
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["banks","taxes","accounts",
                                "accounts_cash","accounts_bank","accounts_prior","accounts_policy","cashflows","names","journals",
                                "subsidiaries","inventories","properties","properties_inv","intangibles","bioassets","progress","others"])
    
    return banks, taxes, accounts, accounts_cash, accounts_bank, accounts_prior, accounts_policy, cashflows, names, journals, subsidiaries, inventories, properties, properties_inv, intangibles, bioassets,progress, others

def get_account_type_data(request, entity, token, mode, status, cash,
                          banks, taxes, accounts, 
                          accounts_cash, accounts_bank, accounts_prior, accounts_policy, 
                          cashflows, names, journals, subsidiaries, 
                          inventories, properties, properties_inv, intangibles, bioassets,
                          progress, others):
    account_type = None
    type_sub = None
    cashflow = False
    control = None
    controls = None
    control_type = None
    control_name = ""

    account = fetchObject(token,accounts)

    type_m=""
    if account:
        type = account.account_type
        type_m = type
        if type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
            type = account.account_parent.account_type
            type_sub = "sub"

        if type in ["petty","cash","bank"]:
            account_type = type
            control = None
            controls = None
            control_type = None
            cashflow = False
        elif type in ["normal","tax","oci","cumulative","summary"]:
            account_type = type
            control = None
            controls = None
            control_type = None
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "prior":
            account_type = type
            control = None
            accounts = accounts_prior
            controls = None
            control_type = None
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "policy":
            account_type = type
            control = None
            accounts = accounts_policy
            controls = None
            control_type = None
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "subsidiary":
            control_name = "Subsidiary"
            account_type = "control"
            control = "subsidiary"
            controls = subsidiaries.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "inventory":
            control_name = "Inventory"
            account_type = "control"
            control = "inventory"
            controls = inventories.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "property":
            control_name = "Property"
            account_type = "control"
            control = "property"
            controls = properties.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "property_inv":
            control_name = "Investment Property"
            account_type = "control"
            control = "property_inv"
            controls = properties_inv.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "intangible":
            control_name = "Intangible"
            account_type = "control"
            control = "intangible"
            controls = intangibles.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "bio":
            control_name = "Bio Assets"
            account_type = "control"
            control = "bio"
            controls = bioassets.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "progress":
            control_name = "Construction in Progress"
            account_type = "control"
            control = "progress"
            controls = progress.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
        elif type == "others":
            control_name = "Other Assets"
            account_type = "control"
            control = "others"
            controls = others.filter(Q(account=account) | Q(account=account.account_parent))
            control_type = ENTRY_CONTROL
            if cash in ["true",True]:
                cashflow = account.account_cashflow if account.account_cashflow else True
    context = {
        "mode": mode,
        "status": status,
        "account_type": account_type,
        "type_m": type_m,
        "type_sub": type_sub,
        "accounts_cash": accounts_cash,
        "accounts_bank": accounts_bank,
        "accounts": accounts,
        "cashflow": cashflow,
        "cashflows": cashflows,
        "banks": banks,
        "taxes": taxes,
        "tax_names": names,
        "journals": journals,
        "control_name": control_name,
        "control": control,
        "controls": controls,
        "control_types": control_type,
    }
    
    return context


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_approve", mode="json")
def transaction_approved(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        reload_page = getPOSTRequest(request,entity,"reload")
        token = getPOSTRequest(request,entity,"token")
        journal = fetchObject(token,entity.journals)
        if journal:
            try:
                journal.journal_approved_status = "approved"
                journal.journal_approved_date = timezone.now()
                journal.journal_approver = request.user.profile
                journal.save()
                return JsonResponse({"status":"success","message": "Journal approved","reload": reload_page})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to approve journal","reload": reload_page,"error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to approve journal","reload":reload_page})


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_unlock", mode="json")
def transaction_modify(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        reload_page = getPOSTRequest(request,entity,"reload")
        token = getPOSTRequest(request,entity,"token")
        journal = fetchObject(token,entity.journals)
        if journal:
            try:
                journal.journal_approved_status = "modify"
                journal.journal_approved_date = timezone.now()
                journal.journal_approver = request.user.profile
                journal.save()
                return JsonResponse({"status":"success","message": "Journal open for modification","reload": reload_page})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to open journal","reload": reload_page,"error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to open journal","reload": reload_page})

def balance(entries):
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")

    special_totals = defaultdict(lambda: {"debit": Decimal("0.00"), "credit": Decimal("0.00")})

    balances = True
    for entry in entries:
        try:
            debit = Decimal(entry.get("debit") or "0")
            credit = Decimal(entry.get("credit") or "0")
        except (InvalidOperation, TypeError):
            raise Exception("Invalid debit/credit value")

        total_debit += debit
        total_credit += credit

        special = entry.get("special")
        if special:
            special_totals[special]["debit"] += debit
            special_totals[special]["credit"] += credit

    if total_debit != total_credit:
        balances = False

    for special, totals in special_totals.items():
        if totals["debit"] != totals["credit"]:
            balances = False
            break

    return balances

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
@perm_required("journal_view",mode="json")
def unapproved_journal(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    type = request.GET.get("type")
    if type == "latest":
        journals=entity.journals.filter(journal_created__gte=timezone.now() - timedelta(days=7)).select_related("journal_fund","journal_bank").order_by("-journal_created")
        info = "Lastest added entries"
    else:
        type = "unapproved"
        journals=entity.journals.select_related("journal_fund","journal_bank").exclude(journal_approved_status="approved")
        info = "Unapproved Transactions"    

    engine_delete = DeleteEntry(request,entity)
    journals=list(journals)
    remove_map=engine_delete.process_bulk(journals)
    for j in journals:
        j.reload = type
        j.remove=remove_map.get(j.token,False)
        if j.entries.filter(entry_remittance_type="dep").exists():
            j.dep = True
        if j.entries.filter(entry_remittance_type="col").exists():
            j.col = True
        
    context = {
        "journals":journals,
        "type":type,
    }
    html_journal = render_to_string("transaction_panel_unapproved_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})


@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
@perm_required("journal_view",mode="json")
def last_journal(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    journals=entity.journals.filter(journal_created__gte=timezone.now() - timedelta(days=7)).select_related("journal_fund","journal_bank").order_by("-journal_created")

    info = "Lastest added entries"
    engine_delete = DeleteEntry(request,entity)
    
    journals=list(journals)
    remove_map=engine_delete.process_bulk(journals)
    for j in journals:
        j.reload = "latest"
        j.remove=remove_map.get(j.token,False)
        if j.entries.filter(entry_remittance_type="dep").exists():
            j.dep = True
        if j.entries.filter(entry_remittance_type="col").exists():
            j.col = True
        
    context = {
        "journals":journals,
        "type":"latest",
    }
    html_journal = render_to_string("transaction_panel_unapproved_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})