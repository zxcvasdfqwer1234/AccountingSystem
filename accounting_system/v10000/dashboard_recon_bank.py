from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Sum, F, Q, DecimalField, ExpressionWrapper
from django.db.models.deletion import ProtectedError
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import render,redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from django.views.decorators.http import require_GET
from django.views.decorators.csrf import csrf_protect
from .forms_recon import recon_add,recon_remove
from .dashboard_ledger import get_tb
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getCutoffPeriod,getFundLabel,getJournalLabel,getCutoffRange2,safeGet
from .unified_functions_main import getListAccounts,getListCutoffs,getListBanks
from .utils.decorators import perm_required,rate_limit
from .dashboard_logs import create_log
import json

class JournalInfo:
    def __init__(self, particulars, debits=0, credits=0):
        self.journal_particulars = particulars
        self.entry_type = "info"
        self.in_bank = None
        self.debit = debits
        self.credit = credits

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("bank_recon_view")
def bank_recon_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    cutoff_js = request.GET.get("cutoffs")
    bank_js = request.GET.get("banks")
    unapproved_js = request.GET.get("unapproved")
    cutoff = readToken(request,cutoff_js)
    cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)

    bank = fetchObject(bank_js,entity.banks)
    
    cutoffs = getListCutoffs(request,entity)
    banks = getListBanks(request,entity)

    context = {}
    bookContext = bankContext = {}
    book_rows = bank_rows = []
    if bank:
        statement_entries = entity.recon_entries.filter(recon_date__lte=cutoff_end,recon_bank=bank,recon_type="statement")
        bookContext,book_rows = bookHelper(request,entity,bank,cutoff_start,cutoff_end,unapproved_js,statement_entries)
        bankContext,bank_rows = bankHelper(request,entity,bank,cutoff_start,cutoff_end,unapproved_js,statement_entries)
    context.update(bookContext)
    context.update(bankContext)
    context.update(reconciliationHelper(request,entity,bank_rows,book_rows))
    breadcrumbs = updateBreadcrumbs(request, "Bank Reconciliation", url=reverse('bank_recon_view'))
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        bank_body = render_to_string("bank_reconciliation_bank_list.html",context,request=request)
        book_body = render_to_string("bank_reconciliation_book_list.html",context,request=request)
        return JsonResponse({"book_body": book_body, "bank_body":bank_body})

    context.update({
        "cutoffs": cutoffs,
        "banks": banks,
        "breadcrumbs": breadcrumbs,
        "year": now().year, 
    })
    return render(request, "bank_reconciliation_panel.html", context)

def get_bank_recon(request,entity,cutoff_js,bank_js,unapproved_js):
    cutoff = readToken(request,cutoff_js)
    cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)
    bank = fetchObject(bank_js,entity.banks)

    if not (cutoff_start and cutoff_end):
        return {}
    book_balance = get_book_balance(request,entity,bank,cutoff_end,unapproved_js)
    bank_balance = get_bank_balance(request,entity,bank,cutoff_start,cutoff_end)

    entries = entity.recon_entries.filter(recon_bank=bank,recon_date__lte=cutoff_end)
    entries = entries.filter(~Q(recon_date_cleared__lt=cutoff_start) | Q(recon_date_cleared__isnull=True))
    entries = entries.exclude(recon_date_cleared__lte=cutoff_end).annotate(sort_check=Coalesce("recon_check","recon_journal__journal_check","recon_journal_entry__entry_journal__journal_check","recon_entry__recon_check")).order_by("recon_date","recon_type","sort_check")
    
    cm_entries = entries.filter(recon_type__in=["bankCredit","creditMemo"])
    cm,cm_balance = get_recon_entries(request,cm_entries,bank,"cm")

    dm_entries = entries.filter(recon_type__in=["bankDebit","debitMemo"])
    dm,dm_balance = get_recon_entries(request,dm_entries,bank,"dm")

    book_others_entries = entries.filter(recon_type__in=["bookAdjusting","bookAdjusted"])
    book_others,book_others_balance = get_recon_entries(request,book_others_entries,bank,"book_others")

    dit_entries = entries.filter(recon_type__in=["bookInTransit","depositInTransit"])
    dit,dit_balance = get_recon_entries(request,dit_entries,bank,"dit")

    oc_entries = entries.filter(recon_type__in=["bookCheck","outstandingCheck"])
    oc,oc_balance = get_recon_entries(request,oc_entries,bank,"oc")

    bank_others_entries = entries.filter(recon_type__in=["bankAdjusting","bankAdjusted"])
    bank_others,bank_others_balance = get_recon_entries(request,bank_others_entries,bank,"bank_others")

    book_adjusted = book_balance + cm_balance - dm_balance + book_others_balance
    bank_adjusted = bank_balance + dit_balance - oc_balance + bank_others_balance

    preparer = entries.filter(recon_type="preparer").first()
    

    recon_difference = book_adjusted - bank_adjusted 
    recon = {
        "book_balance": book_balance,
        "cm": cm,
        "cm_balance": cm_balance,
        "dm": dm,
        "dm_balance": dm_balance,
        "book_others": book_others,
        "book_others_balance": book_others_balance,
        "book_adjusted": book_adjusted,
        "bank_balance": bank_balance,
        "dit": dit,
        "dit_balance": dit_balance,
        "oc": oc,
        "oc_balance": oc_balance,
        "bank_others": bank_others,
        "bank_others_balance": bank_others_balance,
        "bank_adjusted": bank_adjusted,
        "recon_difference": recon_difference,
        "preparer": preparer
    }
    return recon

def get_book_balance(request,entity,bank,cutoff,unapproved_js,beginning=False):
    if beginning:
        entries = entity.entries.filter(Q(entry_journal__journal_date__lt=cutoff) | Q(entry_journal__journal_type="beginning"),entry_bank=bank)
    else:
        entries = entity.entries.filter(Q(entry_journal__journal_date__lte=cutoff) | Q(entry_journal__journal_type="beginning"),entry_bank=bank)
    if not unapproved_js:
        entries = entries.filter(entry_journal__journal_approved_status="approved")
    totals = entries.aggregate(
        total_debit=Coalesce(Sum("entry_amount_debit"), Decimal("0")),
        total_credit=Coalesce(Sum("entry_amount_credit"), Decimal("0")),
    )

    book_balance = totals["total_debit"] - totals["total_credit"]

    return book_balance

def get_bank_balance(request,entity,bank,cutoff_start,cutoff_end):
    entries = entity.recon_entries.filter(recon_date__range=(cutoff_start,cutoff_end),recon_type="balance",recon_bank=bank)

    totals = entries.aggregate(
        total_debit=Coalesce(Sum("recon_debit"), Decimal("0")),
        total_credit=Coalesce(Sum("recon_credit"), Decimal("0")),
        )
    
    bank_balance = totals["total_credit"] - totals["total_debit"]

    return bank_balance

def get_recon_entries(request,recon_entries,bank,type):
    result = []
    balance = 0
    for entry in recon_entries:
        journal = ""
        date = ""
        name = ""
        reference = ""
        check = ""
        amount = Decimal(0.00)
        particulars = ""
        if entry.recon_journal:
            journal = entry.recon_journal
            if journal.journal_type == "collection":
                journal_entry = entry.recon_journal_entry
                if journal_entry:
                    journal = journal_entry.entry_journal
                if not journal:
                    continue
                date = journal.journal_date
                reference = journal.journal_jev
                particulars = journal_entry.entry_remittance_name if journal_entry.entry_remittance_name else ""
                check = journal_entry.entry_remittance_number if journal_entry.entry_remittance_number else ""
                totals = journal_entry.entries.filter(entry_bank=bank).aggregate(
                    total_debit=Coalesce(Sum("entry_amount_debit"), Decimal("0")),
                    total_credit=Coalesce(Sum("entry_amount_credit"), Decimal("0")),
                )
            else:
                date = journal.journal_date
                reference = journal.journal_jev
                particulars = journal.journal_name if journal.journal_name else ""
                check = journal.journal_check if journal.journal_check else ""
                totals = journal.entries.filter(entry_bank=bank).aggregate(
                    total_debit=Coalesce(Sum("entry_amount_debit"), Decimal("0")),
                    total_credit=Coalesce(Sum("entry_amount_credit"), Decimal("0")),
                )
            if type == "cm":
                amount = totals["total_credit"] - totals["total_debit"] 
            elif type == "dm":
                amount = totals["total_debit"] - totals["total_credit"] 
            elif type == "oc":
                amount = totals["total_credit"] - totals["total_debit"] 
            elif type == "dit":
                amount = totals["total_debit"] - totals["total_credit"] 
            elif type == "bank_others":
                amount = totals["total_debit"] - totals["total_credit"] 
            elif type == "book_others":
                amount = totals["total_credit"] - totals["total_debit"]
        elif entry.recon_entry:
            journal = entry.recon_entry
            date = journal.recon_date
            name = entry.recon_name if entry.recon_name else ""
            check = entry.recon_check if entry.recon_check else ""
            particulars = journal.recon_particulars
            if type == "cm":
                amount = journal.recon_credit
            elif type == "dm":
                amount = journal.recon_debit
            elif type == "oc":
                amount = journal.recon_credit
            elif type == "dit":
                amount = journal.recon_debit
            elif type == "bank_others":
                reference = ""
                amount = journal.recon_debit - journal.recon_credit
            elif type == "book_others":
                reference = entry.recon_reference if entry.recon_reference else ""
                amount = journal.recon_credit - journal.recon_debit
        else:
            date = entry.recon_date
            name = entry.recon_name if entry.recon_name else ""
            check = entry.recon_check if entry.recon_check else ""
            particulars = entry.recon_particulars
            if type == "cm":
                amount = entry.recon_credit
            elif type == "dm":
                amount = entry.recon_debit
            elif type == "oc":
                amount = entry.recon_credit
            elif type == "dit":
                amount = entry.recon_debit
            elif type == "bank_others":
                amount = entry.recon_credit - entry.recon_debit
            elif type == "book_others":
                reference = entry.recon_reference if entry.recon_reference else ""
                amount = entry.recon_debit - entry.recon_credit
        balance += amount
        result.append({
            "date":date,
            "name":name,
            "reference":reference,
            "check":check,
            "particulars":particulars,
            "amount":amount
        })

    return result,balance

def get_recon_label(type):
    label = ""
    if type == "clear":
        label = "Clear Reconciliation Entry"
    elif type == "bookCheck":
        label = "Outstanding Check"
    elif type == "bookInTransit":
        label = "Deposit in Transit"
    elif type == "bookAdjusting":
        label = "Book Adjusting Entry"
    elif type == "balance":
        label = "Bank Balance"
    elif type == "statement":
        label = "Bank Statement Entry"
    elif type == "bankDebit":
        label = "Debit Memo"
    elif type == "bankCredit":
        label = "Credit Memo"
    elif type == "bankAdjusting":
        label = "Bank Adjusting Entry"
    return label


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def bank_recon_multi(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode("utf-8"))
            rows = data.get("rows",[])
            bank_js = data.get("bank")
            bank = fetchObject(bank_js,entity.banks)
            if not bank:
                raise Exception("Cannot find bank to reconcile")
            
            cutoff_js = data.get("cutoff")
            cutoff = readToken(request,cutoff_js)
            cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)
            if not (cutoff_start and cutoff_end):
                raise Exception("Cannot determine reconciling cutoff")

            errors = []
            for idx, row in enumerate(rows):
                logger = {
                    "row": idx,
                    "status": "failed",
                    "message": "",
                }
                try:
                    e_data = {
                        "date":safeGet(row,0).strip(),
                        "particulars":safeGet(row,1).strip(),
                        "other":safeGet(row,2).strip(),
                        "check":safeGet(row,3).strip(),
                        "debit":safeGet(row,4).strip(),
                        "credit":safeGet(row,5).strip(),
                    }
                    form = recon_add(e_data)
                    if not form.is_valid():
                        raise Exception("Invalid entry")
                    data = form.mapped_data
                    recon_bank,recon_date,recon_check,recon_reference,recon_name,recon_particulars,recon_others,recon_debit,recon_credit,recon_date_cleared = saveHelperValidation(request,entity,None,"statement",bank,data)
                    if not cutoff_start <= recon_date <= cutoff_end:
                        raise Exception("Cannot add reconciling item outside of cutoff range")
                    recon = entity.recon_entries.create(
                        recon_bank=recon_bank,
                        recon_type = "statement",
                        recon_date = recon_date,
                        recon_particulars = recon_particulars,
                        recon_others = recon_others,
                        recon_check = recon_check,
                        recon_debit = recon_debit,
                        recon_credit = recon_credit,
                        recon_creator = request.user.profile
                    )
                    create_log(request,entity,"recon_entries","add","",recon)
                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": "Succeeded in importing but may not include invalid bank statement","error":errors})
            else:
                return JsonResponse({"status": "success", "message": "Succeedded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to import bank statement", "error":str(e)})
    return JsonResponse({"status": "error", "message": "Failed to import bank statement"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def bank_recon_get(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    result = None
    message = ""
    if request.method == "POST":
        form = recon_add(request.POST)
        type_js = request.POST.get("type")
        cutoff = request.POST.get("cutoff")
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        
        data = form.mapped_data
        result,recon_item,message = saveHelper(request,entity,data)
        if result == "success":
            if type_js == "clear":
                type = type_js
                if recon_item.recon_journal:
                    if recon_item.recon_journal.journal_type == "collection":
                        check = recon_item.recon_journal_entry.entry_remittance_number
                    else:
                        check = recon_item.recon_journal.journal_check
                else:
                    check = recon_item.recon_check

                if check:
                    modal = f"Update {check} clearing date"
                else:
                    modal = "Update clearing date"
            else:
                type = recon_item.recon_type
                modal = f"Update {get_recon_label(type)}"
            bank = str(recon_item.recon_bank_id)
            mode = "view"
            token = recon_item.token
        else:
            return JsonResponse({"status": result, "message": "Failed to save reconciling","error": message})
    else:
        token = request.GET.get("token")
        recon_item = fetchObject(token,entity.recon_entries)
        type_js = request.GET.get("type")
        cutoff = request.GET.get("cutoff")
        if recon_item:
            if type_js == "clear":
                type = type_js
                if recon_item.recon_journal:
                    if recon_item.recon_journal.journal_type == "collection":
                        check = recon_item.recon_journal_entry.entry_remittance_number
                    else:
                        check = recon_item.recon_journal.journal_check
                else:
                    check = recon_item.recon_check

                if not recon_item.recon_date_cleared:
                    mode = "edit"
                    if check:
                        modal = f"{check} clearing date"
                    else:
                        modal = "Clearing date"
                else:
                    mode = request.GET.get("mode") 
                    if check:
                        modal = f"Update {check} clearing date"
                    else:
                        modal = "Update clearing date"
            else:
                type = recon_item.recon_type
                mode = request.GET.get("mode") 
                modal = f"Update {get_recon_label(type)}"
            bank = str(recon_item.recon_bank_id)
        else:
            type = type_js
            bank = request.GET.get("banks")
            modal = f"Add {get_recon_label(type)}"
            mode = "add"
    context = {
        "modal_title": modal,
        "modal_url": "bank_recon_get",
        "token": token,
        "mode": mode,
        "bank": bank,
        "cutoff": cutoff,
        "type": type,
        "entry": recon_item,
    }
    html_modal = render_to_string("bank_reconciliation_new.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message,"reload":"recon"})

def saveHelper(request,entity,data):
    try:
        with transaction.atomic():
            token = request.POST.get("token")
            type = request.POST.get("type")
            cutoff_js = request.POST.get("cutoff")
            cutoff = readToken(request,cutoff_js)
            cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)
            if not (cutoff_start and cutoff_end):
                raise Exception("Cannot determine reconciling cutoff")
            
            recon = fetchObject(token,entity.recon_entries)
            if recon:
                p_checked = permCheck(request, "bank_recon_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                recon_bank = recon.recon_bank
                if type == "clear":
                    recon_type = type
                    recon_bank,recon_date,recon_check,recon_reference,recon_name,recon_particulars,recon_others,recon_debit,recon_credit,recon_date_cleared = saveHelperValidation(request,entity,recon,recon_type,recon_bank,data)
                    if recon_date_cleared:
                        if not cutoff_start <= recon_date_cleared <= cutoff_end:
                            raise Exception("Cannot clear item outside of cutoff range")
                    log = create_log(request,entity,"recon","update","clear",recon)
                    recon.recon_date_cleared = recon_date_cleared
                    recon.recon_creator = request.user.profile
                    recon.save()
                    create_log(request,entity,"recon_entries","update","clear",recon,log)
                else:
                    recon_type = recon.recon_type
                    recon_bank,recon_date,recon_check,recon_reference,recon_name,recon_particulars,recon_others,recon_debit,recon_credit,recon_date_cleared = saveHelperValidation(request,entity,recon,recon_type,recon_bank,data)
                    if not cutoff_start <= recon_date <= cutoff_end:
                        recon_date = recon.recon_date
                    log = create_log(request,entity,"recon","update","",recon)
                    recon.recon_date = recon_date
                    recon.recon_check = recon_check
                    recon.recon_reference = recon_reference
                    recon.recon_name = recon_name
                    recon.recon_particulars = recon_particulars
                    recon.recon_others = recon_others
                    recon.recon_date_cleared = recon_date_cleared
                    recon.recon_debit = recon_debit
                    recon.recon_credit = recon_credit
                    recon.recon_creator = request.user.profile
                    recon.save()
                    create_log(request,entity,"recon_entries","update","",recon,log)
            if not recon:
                p_checked = permCheck(request, "bank_recon_add", mode="json")
                if p_checked is not True:
                    return p_checked
                recon_type = request.POST.get("type")
                recon_bank_js = request.POST.get("bank")
                recon_bank = fetchObject(recon_bank_js,entity.banks)
                recon_bank,recon_date,recon_check,recon_reference,recon_name,recon_particulars,recon_others,recon_debit,recon_credit,recon_date_cleared = saveHelperValidation(request,entity,None,recon_type,recon_bank,data)
                if not cutoff_start <= recon_date <= cutoff_end:
                    raise Exception("Cannot add reconciling item outside of cutoff range")
                recon = entity.recon_entries.create(
                    recon_bank = recon_bank,
                    recon_type = recon_type,
                    recon_date = recon_date,
                    recon_check = recon_check,
                    recon_reference = recon_reference,
                    recon_name = recon_name,
                    recon_particulars = recon_particulars,
                    recon_others = recon_others,
                    recon_debit = recon_debit,
                    recon_credit = recon_credit,
                    recon_creator = request.user.profile
                )
                create_log(request,entity,"recon_entries","add","",recon)

            return "success", recon, "Reconciling item has been saved"
    except Exception as e:
        return "error", None, str(e)

def saveHelperValidation(request,entity,recon,type,bank,data):
    recon_date = recon.recon_date if recon else None
    recon_date_cleared = recon.recon_date_cleared if recon else None
    recon_check = recon.recon_check if recon else None
    recon_name = recon.recon_name if recon else None
    recon_particulars = recon.recon_particulars if recon else None
    recon_reference = recon.recon_reference if recon else None
    recon_others = recon.recon_others if recon else None
    recon_debit = recon.recon_debit if recon else Decimal(0.00)
    recon_credit = recon.recon_credit if recon else  Decimal(0.00)

    if not type in ["clear","bookCheck","bookInTransit","bookAdjusting","balance","statement","bankDebit","bankCredit","bankAdjusting"]:
        raise Exception("Type not found")
    
    if not bank:
        raise Exception("Bank not found")
    
    if type == "clear":
        recon_date_cleared = data["recon_date_cleared"]
        if recon_date_cleared:
            if recon_date > recon_date_cleared:
                raise Exception("Clearing date must not before entry date")

    if type == "bookCheck":
        recon_date = data["recon_date"]
        recon_name = data["recon_name"]
        recon_particulars = data["recon_particulars"]
        recon_check = data["recon_check"]
        recon_reference = data["recon_reference"]
        recon_credit = data["recon_credit"] if data["recon_credit"] else Decimal(0.00)
    
    if type == "bookInTransit":
        recon_date = data["recon_date"]
        recon_name = data["recon_name"]
        recon_particulars = data["recon_particulars"]
        recon_check = data["recon_check"]
        recon_reference = data["recon_reference"]
        recon_debit = data["recon_debit"] if data["recon_debit"] else Decimal(0.00)
    
    if type == "bookAdjusting":
        recon_date = data["recon_date"]
        recon_name = data["recon_name"]
        recon_particulars = data["recon_particulars"]
        recon_check = data["recon_check"]
        recon_reference = data["recon_reference"]
        recon_debit = data["recon_debit"] if data["recon_debit"] else Decimal(0.00)
        recon_credit = data["recon_credit"] if data["recon_credit"] else Decimal(0.00)
    
    if type == "balance":
        recon_date = data["recon_date"]
        recon_debit = data["recon_debit"] if data["recon_debit"] else Decimal(0.00)
        recon_credit = data["recon_credit"] if data["recon_credit"] else Decimal(0.00)
    
    if type == "statement":
        recon_date = data["recon_date"]
        recon_particulars = data["recon_particulars"]
        recon_others = data["recon_others"]
        recon_check = data["recon_check"]
        recon_debit = data["recon_debit"] if data["recon_debit"] else Decimal(0.00)
        recon_credit = data["recon_credit"] if data["recon_credit"] else Decimal(0.00)
    
    if type == "bankDebit":
        recon_date = data["recon_date"]
        recon_particulars = data["recon_particulars"]
        recon_debit = data["recon_debit"] if data["recon_debit"] else Decimal(0.00)
    
    if type == "bankCredit":
        recon_date = data["recon_date"]
        recon_particulars = data["recon_particulars"]
        recon_credit = data["recon_credit"] if data["recon_credit"] else Decimal(0.00)
    
    if type == "bankAdjusting":
        recon_date = data["recon_date"]
        recon_particulars = data["recon_particulars"]
        recon_debit = data["recon_debit"] if data["recon_debit"] else Decimal(0.00)
        recon_credit = data["recon_credit"] if data["recon_credit"] else Decimal(0.00)

    if type == "preparer":
        recon_date = data["recon_date"]
        recon_name = data["recon_name"]

    if not recon_date:
        if not type == "clear":
            raise Exception("Date is required")
        
    return bank,recon_date,recon_check,recon_reference,recon_name,recon_particulars,recon_others,recon_debit,recon_credit,recon_date_cleared


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("bank_recon_edit", mode="json")
def bank_recon_toggle(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':
        token = request.POST.get("token")
        type = request.POST.get("type")
        bank_js=request.POST.get("bank")
        bank=fetchObject(bank_js,entity.banks)
        result,recon,message=bank_recon_toggle_helper(request,entity,token,bank,type)
        return JsonResponse({"status":result,"message": message,"reload":"recon"}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to add reconciling item"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("bank_recon_edit", mode="json")
def bank_recon_multi_toggle(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':
        data = json.loads(request.body.decode("utf-8"))
        type = data.get("type")
        selected = data.get("selected", [])
        cutoff_js = data.get("cutoffs")
        cutoff = readToken(request,cutoff_js)
        bank_js= data.get("banks")
        bank=fetchObject(bank_js,entity.banks)
        form = recon_add({"date_cleared":data.get("date_cleared","")})
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
        data = form.mapped_data
        cleared = data["recon_date_cleared"]
        errors = []
        if selected:
            if type == "multi_debitMemo":
                type = "debitMemo"
            if type == "multi_creditMemo":
                type = "creditMemo"
            if type == "multi_bankAdjusted":
                type = "bankAdjusted"
            if type == "multi_clearEntryBank":
                type = "clearEntryBank"
            if type == "multi_outstandingCheck":
                type = "outstandingCheck"
            if type == "multi_depositInTransit":
                type = "depositInTransit"
            if type == "multi_bookAdjusted":
                type = "bookAdjusted"
            if type == "multi_clearEntryBook":
                type = "clearEntryBook"
            for s in selected:
                token = s.get("recon")
                token_type = s.get("type")
                if not token_type in ["recon","entry"]:
                    continue
                reference = s.get("reference")
                logger = {
                    "row": reference,
                    "status": "failed",
                    "message": "",
                }
                message = ""
                result,recon,message=bank_recon_toggle_helper(request,entity,token,bank,type,token_type,cutoff,cleared)
                if result == "error":
                    logger["message"] = str(message)
                    errors.append(logger)
                    continue

        if errors:   
            return JsonResponse({"status": "info", "message": "Succeeded in importing but may not include invalid flags","error":errors})
        else:
            return JsonResponse({"status":"success","message": "Successfuly updated reconciling items","reload":"recon"}) 
    else:
        return JsonResponse({"status":"error","message": "Failed to add reconciling item"})
    
def bank_recon_toggle_helper(request,entity,token,bank,type,multi=None,cutoff=None,cleared=None):
    try:
        with transaction.atomic():
            recon = None
            journal = None
            journal_entry = None
            entry = None
            recon_bank = None
            recon_date = None
            message = "Reconciling item has been saved"
            if multi == "recon":
                if type in ["clearEntryBank","clearEntryBook"]:
                    recon = fetchObject(token,entity.recon_entries)
                    if not recon:
                        raise Exception("Cannot find entry")
                    if not cutoff and not cleared:
                        raise Exception("Cannot determine cutoff or clear dates")
                    cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)
                    if recon.recon_date > cleared:
                        raise Exception("Clearing date must not before entry date")
                    if not cutoff_start <= cleared <= cutoff_end:
                        raise Exception("Cannot clear item outside of cutoff range")
                    log = create_log(request,entity,"recon","update","clear",recon)
                    recon.recon_date_cleared = cleared
                    recon.recon_creator = request.user.profile
                    recon.save()
                    create_log(request,entity,"recon_entries","update","clear",recon,log)
                    return "success",recon,message
                else:
                    return "error",None,"This entry cannot be changed to another reconciling item"
            else:
                if type in ["clearBank","unclearEntryBank"]:
                    message2 = "Cannot find reconciling item"
                    message3 = "Reconciling item has been removed"
                    if type == "unclearEntryBank":
                        message2 = "Cannot find entry"
                        message3 = "Entry has been uncleared"

                    entry = fetchObject(token,entity.recon_entries)
                    if not entry and not entry.recon_type == "statement":
                        raise Exception(message2)
                    recon = entry.recon_entries.all().first()
                    if not recon:
                        raise Exception(message2)
                    recon.delete()
                    create_log(request,entity,"recon_entries","delete","",recon)
                    return "success", recon, message3

                if type in ["debitMemo","creditMemo","bankAdjusted","clearEntryBank"]:
                    message2 = "Cannot find reconciling item from bank entries"
                    if type == "clearEntryBook":
                        message2 = "Cannot find entry"
                        message = "Entry has been cleared"

                    entry = fetchObject(token,entity.recon_entries)
                    if not entry:
                        raise Exception(message2)
                    
                    recon = entry.recon_entries.all().first()
                    recon_bank = entry.recon_bank
                    recon_date = entry.recon_date

                if type in ["clearBook","unclearEntryBook"]:
                    message2 = "Cannot find reconciling item"
                    message3 = "Reconciling item has been removed"
                    if type == "unclearEntryBook":
                        message2 = "Cannot find entry"
                        message3 = "Entry has been uncleared"

                    journal = fetchObject(token,entity.journals)
                    if not journal:
                        journal_entry = fetchObject(token,entity.entries)
                        if journal_entry:
                            journal = journal_entry.entry_journal
                    if not journal:
                        raise Exception(message2)
                    if journal.journal_type == "collection":
                        if not journal_entry:
                            raise Exception("Cannot find reconciling item")
                    recon = journal.recon_entries.all().first()
                    if not recon:
                        raise Exception(message2)
                    recon.delete()
                    create_log(request,entity,"recon_entries","delete","",recon)
                    return "success", recon, message3
                
                if type in ["outstandingCheck","depositInTransit","bookAdjusted","clearEntryBook"]:
                    message2 = "Cannot find reconciling item from book entries"
                    if type == "clearEntryBook":
                        message2 = "Cannot find entry"
                        message = "Entry has been cleared"

                    journal = fetchObject(token,entity.journals)
                    if not journal:
                        journal_entry = fetchObject(token,entity.entries)
                        if journal_entry:
                            journal = journal_entry.entry_journal
                    if not journal:
                        raise Exception(message2)
                    if journal.journal_type == "collection":
                        if not journal_entry:
                            raise Exception("Cannot find reconciling item")
                    if not bank:
                        raise Exception("Cannot find bank to be reconciled")
                    recon = journal.recon_entries.all().first()
                    recon_bank = bank
                    recon_date = journal.journal_date

                if not journal and not entry:
                    raise Exception("Cannot find reconciling item")
                
                if recon:
                    log = create_log(request,entity,"recon_entries","modify","",recon)
                    recon.recon_type = type
                    recon.recon_creator = request.user.profile
                    recon.save()
                    create_log(request,entity,"recon_entries","modify","",recon,log)
                else:
                    recon = entity.recon_entries.create(
                        recon_bank = recon_bank,
                        recon_type = type,
                        recon_date = recon_date,
                        recon_journal = journal,
                        recon_journal_entry = journal_entry,
                        recon_entry = entry,
                        recon_creator = request.user.profile
                    )
                    create_log(request,entity,"recon_entries","add","",recon)
                return "success", recon, message
    except Exception as e:
        return "error", None, str(e)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("bank_recon_delete", mode="json")
def bank_recon_delete(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        token = request.POST.get("token")
        recon = fetchObject(token,entity.recon_entries)
        cutoff_js = request.POST.get("cutoff")
        cutoff = readToken(request,cutoff_js)
        cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)
        if not (cutoff_start and cutoff_end):
            raise Exception("Cannot determine reconciling cutoff")
        if recon:
            form = recon_remove(recon,request.POST)
            if not form.is_valid():
                error_messages = [
                    f"{form.fields[fields].label}: {err}"
                    for fields, errors in form.errors.items()
                    for err in errors
                ]
                return JsonResponse({"status": "error","message":error_messages})
            
            with transaction.atomic():
                try:
                    create_log(request,entity,"recon","delete","",recon)
                    if recon.recon_journal or recon.recon_journal_entry or recon.recon_entry:
                        raise Exception("Cannot remove reconciling item referenced by an actual entry")
                    if not cutoff_start <= recon.recon_date <= cutoff_end:
                        raise Exception("Cannot remove reconciling item outside of cutoff range it was created")
                    recon.delete()
                    return JsonResponse({"status":"success","message": "Reconciliation entry has been removed","reload":"recon"})
                except ProtectedError as e:
                    return JsonResponse({"status":"error","message": "Failed to remove reconciliation entry","error": "Reconciliation entry is protected"})
                except Exception as e:
                    return JsonResponse({"status":"error","message": "Failed to remove reconciliation entry", "error": str(e)})
        journal = fetchObject(token,entity.journals)
        if journal:
            recon = journal.recon_entries.all().first()
            form = recon_remove(recon,request.POST)
            if not form.is_valid():
                error_messages = [
                    f"{form.fields[fields].label}: {err}"
                    for fields, errors in form.errors.items()
                    for err in errors
                ]
                return JsonResponse({"status": "error","message":error_messages})
            with transaction.atomic():
                try:
                    create_log(request,entity,"recon","delete","",recon)
                    if not cutoff_start <= recon.recon_date <= cutoff_end:
                        raise Exception("Cannot remove reconciling item outside of cutoff range it was created")
                    recon.delete()
                    return JsonResponse({"status":"success","message": "Reconciliation entry has been removed","reload":"recon"})
                except ProtectedError as e:
                    return JsonResponse({"status":"error","message": "Failed to remove reconciliation entry","error": "Reconciliation entry is protected"})
                except Exception as e:
                    return JsonResponse({"status":"error","message": "Failed to remove reconciliation entry", "error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to remove reconciliation entry"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("bank_recon_delete", mode="json")
def bank_recon_reset(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':
        cutoff_js = request.POST.get("cutoff")
        cutoff = readToken(request,cutoff_js)
        bank_js = request.POST.get("bank")
        bank = fetchObject(bank_js,entity.banks)
        type = request.POST.get("type")
        cutoff_start,cutoff_end = getCutoffRange2(request,entity,cutoff)
        if not (cutoff_start and cutoff_end):
            raise Exception("Cannot determine reconciling cutoff")
        if not bank:
            raise Exception("Cannot determine bank to reconcile")
        if type == "book":
            recon_types = ["bookCheck","bookInTransit","bookAdjusting","outstandingCheck","depositInTransit","bookAdjusted","clearEntryBook"]
        elif type == "bank":
            recon_types = ["bankDebit","bankCredit","bankAdjusting","debitMemo","creditMemo","bankAdjusted","clearEntryBank"]
        else:
            raise Exception("Cannot determine reconciling type")
        
        form = recon_remove(None,request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})
                
        with transaction.atomic():
            try:
                # create_log(request,entity,"recon","reset",f"{cutoff_start} to {cutoff_end}: {bank}",None)
                reconciling = entity.recon_entries.filter(recon_bank=bank,recon_date__range=(cutoff_start,cutoff_end),recon_type__in=recon_types)
                cleared = entity.recon_entries.filter(recon_bank=bank,recon_date_cleared__range=(cutoff_start,cutoff_end))
                for recon in reconciling:
                    try:
                        recon.delete()
                    except ProtectedError:
                        pass

                cleared.update(recon_date_cleared=None)
                return JsonResponse({"status":"success","message": "Reconciliation entries has been cleared","reload":"recon"})
            except ProtectedError as e:
                return JsonResponse({"status":"error","message": "Failed to reset reconciliation entries","error": "Reconciliation entries is protected"})
            except Exception as e:
                return JsonResponse({"status":"error","message": "Failed to reset reconciliation entries", "error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to reset reconciliation entries"})

def bankStatus(recon,end):
    label = ""
    if recon:
        recon_type = recon.recon_type
        recon_cleared = recon.recon_date_cleared
        if recon_type in ["debitMemo","bankDebit"]:
            if recon_cleared:
                if recon_cleared <= end:
                    label = f"Debit Memo Cleared - {recon_cleared}"
                    return label
            label = "Debit Memo"
        if recon_type in ["creditMemo","bankCredit"]:
            if recon_cleared:
                if recon_cleared <= end:
                    label = f"Credit Memo Cleared - {recon_cleared}"
                    return label
            label = "Credit Memo"

        if recon_type in ["outstandingCheck","bookCheck"]:
            if recon_cleared:
                if recon_cleared <= end:
                    label = f"Outstanding Check Cleared - {recon_cleared}"
                    return label
            label = "Outstanding Check"
        if recon_type in ["depositInTransit","bookInTransit"]:
            if recon_cleared:
                if recon_cleared <= end:
                    label = f"Deposit In Transit Cleared - {recon_cleared}"
                    return label
            label = "Deposit In Transit"
                
        if recon_type in ["bankAdjusting","bookAdjusting"]:
            if recon_cleared:
                if recon_cleared <= end:
                    label = f"Adjusting Entry Cleared - {recon_cleared}"
                    return label
            label = "Adjusting Entry"
                
        if recon_type in ["bankAdjusted","bookAdjusted"]:
            if recon_cleared:
                if recon_cleared <= end:
                    label = f"For Adjustment Cleared - {recon_cleared}"
                    return label
            label = "For Adjustment"

    return label

def reconRemove(recon,start,end):
    if recon:
        if recon.recon_journal or recon.recon_journal_entry or recon.recon_entry or recon.recon_date_cleared:
            return False
        if not start <= recon.recon_date <= end:
            return False
    return True

def bookHelper(request,entity,bank,start,end,unapproved_js,statement_entries):
    if not bank:
        return {},[]
    debits = 0
    credits = 0
    recon_debits = 0
    recon_credits = 0
    journal_rows = []
                
    bankJournals = entity.recon_entries.filter(recon_bank=bank,recon_type__in=["outstandingCheck","depositInTransit","bookAdjusted","bookCheck","bookInTransit","bookAdjusting"]).annotate(
        sort_check=Coalesce("recon_check","recon_journal__journal_check","recon_journal_entry__entry_journal__journal_check")).order_by("recon_date","sort_check")
    bankJournals = bankJournals.exclude(
        recon_type__in=["outstandingCheck","depositInTransit","bookAdjusted"],
        recon_date__range=(start,end)
    )
    bankJournals = bankJournals.filter(
        (
            Q(recon_date__range=(start,end)) |
            Q(recon_date__lt=start)
        ) &
        (
            Q(recon_date_cleared__isnull=True) |
            Q(recon_date_cleared__range=(start,end)) |
            Q(recon_date_cleared__gt=end)
        )
    )
    
    journal_rows.append(JournalInfo("PREVIOUS PERIOD RECONCILING ITEMS"))

    if bankJournals:
        for b in bankJournals:
            if b.recon_type in ["bookCheck","bookInTransit","bookAdjusting"]:
                j = b
                j.reconciling = str(b.token)
                j.reload = "recon"
                j.journal_date = j.recon_date
                j.journal_jev = j.recon_reference
                j.journal_name = j.recon_name
                j.journal_check = j.recon_check
                j.journal_particulars = j.recon_particulars
                j.debit = j.recon_debit
                j.credit = j.recon_credit
                j.in_bank = None
                if b.recon_date_cleared:
                    j.in_bank = True
                else:
                    if not j.recon_type == "bookAdjusting":
                        j.in_bank = reconCheck(request,entity,statement_entries,None,None,j,None,start,end,bank,j.debit,j.credit)
                j.entry_type = "recon"
                j.entry_type2 = "recon"
                j.recon_status = bankStatus(b,end)
                j.remove = reconRemove(b,start,end)
                recon_debits += j.debit
                recon_credits += j.credit
                journal_rows.append(j)

            elif b.recon_type in ["outstandingCheck","depositInTransit","bookAdjusted"]:
                j = b.recon_journal
                j.main_token = j.token
                if j.journal_type == "collection":
                    j = b.recon_journal_entry
                    j.journal_date = j.entry_journal.journal_date
                    j.journal_jev = j.entry_journal.journal_jev
                    j.journal_particulars = "Collections and Deposits"
                    j.journal_name = j.entry_remittance_name
                    j.journal_check = j.entry_remittance_number
                    j.main_token = j.entry_journal_id
                j.reconciling = str(b.token)
                j.has_entries = False
                j.reload = "recon"
                j.debit = 0
                j.credit = 0
                j.entry_type = "recon"
                j.recon_status = bankStatus(b,end)
                j.remove = reconRemove(b,start,end)
                entries = j.entries.filter(entry_bank=bank)
                for e in entries:
                    j.has_entries = True
                    j.debit += e.entry_amount_debit or 0
                    j.credit += e.entry_amount_credit or 0
                j.in_bank = None
                if b.recon_date_cleared:
                    j.in_bank = True
                else:
                    if not b.recon_type == "bookAdjusted":
                        j.in_bank = reconCheck(request,entity,statement_entries,None,None,None,j,start,end,bank,j.debit,j.credit)
                if j.has_entries:
                    recon_debits += j.debit
                    recon_credits += j.credit
                    journal_rows.append(j)

    journal_rows.append(JournalInfo("TOTAL PREVIOUS PERIOD RECONCILING ITEMS",recon_debits,recon_credits))
    journal_rows.append(JournalInfo("CURRENT PERIOD ENTRIES"))

    journals = entity.journals.filter(journal_date__range=(start,end),entries__entry_bank=bank).distinct()
    if journals:
        for j in journals:
            if j.journal_type == "collection":
                remittances = j.entries.filter(entry_remittance_type__in=["dep","col"])
                for r in remittances:
                    r.has_entries = False
                    r.reload = "recon"
                    r.journal_date = j.journal_date
                    r.journal_jev = j.journal_jev
                    r.journal_particulars = "Collections and Deposits"
                    r.journal_name = r.entry_remittance_name
                    r.journal_check = r.entry_remittance_number
                    r.debit = 0
                    r.credit = 0
                    r.entry_type = "entry"
                    r.main_token = j.token
                    recon_entry = r.recon_entries.all().first()
                    if recon_entry:
                        r.entry_recon = recon_entry.recon_type
                    entries = r.entries.filter(entry_bank=bank)
                    for e in entries:
                        r.has_entries = True
                        r.debit += e.entry_amount_debit or 0
                        r.credit += e.entry_amount_credit or 0
                    r.in_bank = reconCheck(request,entity,statement_entries,None,r,None,None,start,end,bank,r.debit,r.credit)
                    if r.has_entries:
                        r.recon_status = bankStatus(recon_entry,end)
                        debits += r.debit
                        credits += r.credit
                        journal_rows.append(r)
            else:
                j.has_entries = False
                j.reload = "recon"
                j.debit = 0
                j.credit = 0
                j.entry_type = "entry"
                j.main_token = j.token
                recon_entry = j.recon_entries.all().first()
                if recon_entry:
                    j.entry_recon = recon_entry.recon_type
                entries = j.entries.filter(entry_bank=bank)
                for e in entries:
                    j.has_entries = True
                    j.debit += e.entry_amount_debit or 0
                    j.credit += e.entry_amount_credit or 0
                j.in_bank = reconCheck(request,entity,statement_entries,j,None,None,None,start,end,bank,j.debit,j.credit)
                if j.has_entries:
                    debits += j.debit
                    credits += j.credit
                    j.recon_status = bankStatus(recon_entry,end)
                    journal_rows.append(j)

    journal_rows.append(JournalInfo("TOTAL CURRENT PERIOD ENTRIES",debits,credits))
    book_balance = get_book_balance(request,entity,bank,end,unapproved_js,False)

    book_balance_debit = 0
    book_balance_credit = 0
    if book_balance > 0:
        book_balance_debit = book_balance
    else:
        book_balance_credit = abs(book_balance)

    context = {
        "book_debit":debits,
        "book_credit":credits,
        "book_reconciling_debit":recon_debits,
        "book_reconciling_credit":recon_credits,
        "book_balance_debit": book_balance_debit,
        "book_balance_credit": book_balance_credit
    }
    return context,journal_rows

def bankHelper(request,entity,bank,start,end,unapproved_js,statement_entries):
    if not bank:
        return {},[]
    debits = 0
    credits = 0
    recon_debits = 0
    recon_credits = 0
    journal_rows = []
    bankJournals = entity.recon_entries.filter(recon_bank=bank,recon_type__in=["debitMemo","creditMemo","bankAdjusted","bankDebit","bankCredit","bankAdjusting"]).annotate(
        sort_check=Coalesce("recon_check","recon_entry__recon_check")).order_by("recon_date","sort_check")
    bankJournals = bankJournals.exclude(
        recon_type__in=["debitMemo","creditMemo","bankAdjusted"],
        recon_date__range=(start,end)
    )
    bankJournals = bankJournals.filter(
        (
            Q(recon_date__range=(start,end)) |
            Q(recon_date__lt=start)
        ) &
        (
            Q(recon_date_cleared__isnull=True) |
            Q(recon_date_cleared__range=(start,end)) |
            Q(recon_date_cleared__gt=end)
        )
    )

    journal_rows.append(JournalInfo("PREVIOUS PERIOD RECONCILING ITEMS"))
    if bankJournals:
        for j in bankJournals:
            recon = j.recon_entry
            if recon:
                j.recon_check = recon.recon_check
                j.recon_particulars = recon.recon_particulars
                j.recon_others = recon.recon_others
                j.recon_debit = recon.recon_debit
                j.recon_credit = recon.recon_credit
            j.reload = "recon"
            j.in_book = None
            if j.recon_date_cleared:
                j.in_book = True
            j.entry_type = "recon"
            j.remove = reconRemove(j,start,end)
            j.recon_status = bankStatus(j,end)
            recon_debits += j.recon_debit
            recon_credits += j.recon_credit
            journal_rows.append(j)

    journal_rows.append(JournalInfo("TOTAL PREVIOUS PERIOD RECONCILING ITEMS",recon_debits,recon_credits))
    journal_rows.append(JournalInfo("CURRENT PERIOD ENTRIES"))

    journals = statement_entries.filter(recon_date__range=(start,end)).annotate(
        sort_check=Coalesce("recon_check","recon_entry__recon_check")).order_by("recon_date","sort_check")
    
    if journals:
        for j in journals:
            j.reload = "recon"
            j.entry_type = "statement"
            recon_entry = j.recon_entries.all().first()
            if recon_entry:
                j.entry_recon = recon_entry.recon_type

            debits += j.recon_debit
            credits += j.recon_credit
            
            j.recon_status = bankStatus(recon_entry,end)
            j.remove = reconRemove(j,start,end)
            journal_rows.append(j)

    journal_rows.append(JournalInfo("TOTAL CURRENT PERIOD ENTRIES",debits,credits))
    bankBalance = entity.recon_entries.filter(recon_date__range=(start,end),recon_bank=bank,recon_type="balance").first()
    bank_balance_debit = 0
    bank_balance_credit = 0
    bank_balance_token = ""

    if bankBalance:
        bank_balance_token = bankBalance.token
        bank_balance_debit = bankBalance.recon_debit
        bank_balance_credit = bankBalance.recon_credit

    context = {
        "bank_debit":debits,
        "bank_credit":credits,
        "bank_reconciling_debit":recon_debits,
        "bank_reconciling_credit":recon_credits,
        "bank_balance_token": bank_balance_token,
        "bank_balance_debit": bank_balance_debit,
        "bank_balance_credit": bank_balance_credit
    }
    return context,journal_rows

def reconciliationHelper(request,entity,bank_rows,book_rows):
    # for b in bank_rows:
    #     b.in_book = None
    #     if b.entry_type != "statement":
    #         continue

    #     for j in book_rows:
    #         if j.in_bank == b:
    #             b.in_book = j
    #             break
    return {
        "bank_rows": bank_rows,
        "book_rows": book_rows
    }

def reconCheck(request,entity,statement_entries,journal,entry,recon,recon_entry,start,end,bank,debit,credit):
    result = None
    recon_book = None

    if journal:
        check = str(journal.journal_check or "").lstrip("0")
        recon_book = str(journal.token)
    elif entry:
        check = str(entry.entry_remittance_number or "").lstrip("0")
        recon_book = str(entry.token)
    elif recon:
        check = str(recon.recon_check or "").lstrip("0")
        recon_book = str(recon.token)
    elif recon_entry:
        check = str(recon_entry.journal_check or "").lstrip("0")
        recon_book = str(recon_entry.token)
    else:
        return result
    
    statement_entries = (x for x in statement_entries if str(x.recon_check or "").lstrip("0") == check)
    debit = Decimal(str(debit or 0))
    credit = Decimal(str(credit or 0))

    for s in statement_entries:
        bank_debit = Decimal(str(s.recon_debit or 0))
        bank_credit = Decimal(str(s.recon_credit or 0))

        if debit == bank_credit and credit == bank_debit:
            s.in_book = recon_book
            result = s
            break
    
    return result