from collections import defaultdict
from datetime import datetime,  timedelta
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum, Value, DecimalField, F
from django.db.models.functions import Coalesce
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET
from .journal_engine import JournalInfo,JournalEntry,DeleteEntry
from ..common import CumulativeAccount,SuspenseAccount,GroupConcat
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getCutoffPeriod,getReportDate3,getPriorPrior2CurrentPeriod,getPeriodRange,getCutoffRange,getJournalLabel,getFundLabel,getCutoffCurrentPreviousPeriod,sessionGroupConcat
from .unified_functions_main import getList
from .utils.decorators import perm_required,rate_limit

class Balance:
    def __init__(self, debit, credit):
        self.debit = debit
        self.credit = credit

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
@perm_required("ledger_view")
def ledger_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","specials","banks","taxes","accounts","cumulative"])
    
    
    period_js = request.GET.get("periods")
    cutoff_js = request.GET.get("cutoffs")
    fund_js = request.GET.get("funds")
    special_js = request.GET.get("specials")
    expand_js = request.GET.get("expands")
    zero_js = request.GET.get("zeroes")
    unapproved_js = request.GET.get("unapproved")

    last_period, period_start, period_end = getPeriodRange(request,entity,period_js)
    cutoff_js = makeToken(request,str(period_end))
    breadcrumbs = updateBreadcrumbs(request, "General Ledger", url=reverse('ledger_view'))
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        account_list,control_list,total_debit,total_credit,last_period = get_tb(request,entity,banks,taxes,accounts,cumulative,period_js,cutoff_js,fund_js,special_js,zero_js,unapproved_js,expand_js)

        html_body = render_to_string("ledger_panel_list.html", {
        "expand": expand_js,
        "accounts": account_list,
        "controls": control_list,
        "debit": total_debit, 
        "credit": total_credit
        })
        return JsonResponse({"html_body": html_body})

    return render(request, "ledger_panel.html", {
        "accounts": [],
        "controls": [],
        "funds": funds,
        "specials": specials,
        "periods": entity.periods,
        "expand": expand_js,
        "period": last_period["year"] if last_period else None,
        "debit": 0, 
        "credit": 0,
        "breadcrumbs": breadcrumbs,
        "year": now().year})

def get_tb(request,entity,banks,taxes,accounts,cumulative,period_js,cutoff_js,fund_js,special_js,zero_js,unapproved_js,expand_js,closing_js=False,report_js=False):
    total_debit = 0
    total_credit = 0

    account_map = {}
    account_list = []
    control_list = []
    control_map = {}

    accounts_map = {str(a.token): a for a in accounts}
    banks_map = {str(b.token): b for b in banks}
    taxes_map = {str(t.token): t for t in taxes}

    previous_2,previous_1,previous,current,prev,curr,last_period=get_entries_4(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js)
    entries_previous = previous_1
    entries_current = current

    previous_tax_totals = get_entries_2(request,entries_previous,"tax")
    get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,previous_tax_totals,"previous",cumulative,"tax")

    previous_bank_totals = get_entries_2(request,entries_previous,"bank")
    get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,previous_bank_totals,"previous",cumulative,"bank")

    previous_totals = get_entries_2(request,entries_previous,"")
    get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,previous_totals,"previous",cumulative,"")
    
    tax_totals = get_entries_2(request,entries_current,"tax")
    get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,tax_totals,"current",cumulative,"tax")

    bank_totals = get_entries_2(request,entries_current,"bank")
    get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,bank_totals,"current",cumulative,"bank")

    current_totals = get_entries_2(request,entries_current,"")
    get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,current_totals,"current",cumulative,"",closing_js)

    if zero_js in ["true",True]:
        for acc in accounts:
            key = str(acc.token)
            account = account_map.get(key)
            if not account:
                acc.debit = 0
                acc.credit = 0
                account = acc
                account_list.append(account)
                account_map[key] = account

    def get_sort_key(acc):
        if getattr(acc, "token", None) == "suspense_account":
            return (2, "ZZZ_SUSPENSE")
        if getattr(acc, "token", None) == "suspense_cumulative":
            return (3, "ZZZ_CUMULATIVE")

        return (1, getattr(acc, "account_code", ""))

    account_list = sorted(account_list, key=get_sort_key)

    for acc in account_list:
        debit = getattr(acc, "debit", 0)
        credit = getattr(acc, "credit", 0)

        dr, cr, p_dr, p_cr= balance_helper(acc.account_balance,debit,credit)
        acc.net_debit = dr
        acc.net_credit = cr
        
        if not expand_js in ["true",True]:
            total_debit += acc.net_debit
            total_credit += acc.net_credit
        else:
            if not acc.account_type in ["bank","tax"]:
                total_debit += acc.net_debit
                total_credit += acc.net_credit
            else:
                for c in control_list:
                    account_token = fetchObject(c["account_token"],entity.accounts)
                    if not acc == account_token:
                        continue
                    if c["type"] == "bank":
                        control = fetchObject(c["control_token"],banks)
                        c["control_name"] = f"{control.bank_name} {control.bank_description}" if control else ""
                        c["control_code"] = control.bank_code if control else ""
                    elif c["type"] == "tax":
                        control = fetchObject(c["control_token"],taxes)
                        c["control_name"] = control.tax_name if control else ""
                        c["control_code"] = control.tax_code if control else ""

                    dr, cr, p_dr, p_cr = balance_helper(c["balance"],c["debit"],c["credit"])

                    c["net_debit"] = dr
                    c["net_credit"] = cr
                    
                    total_debit += dr
                    total_credit += cr

    return account_list,control_list,total_debit,total_credit,last_period

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
@perm_required("journal_view",mode="json")
def ledger_journal(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["banks","taxes","accounts"])

    period_js = request.GET.get("periods")
    cutoff_js = request.GET.get("cutoffs")
    fund_js = request.GET.get("funds")
    special_js = request.GET.get("specials")
    special_token_js = request.GET.get("special")
    account_js = request.GET.get("account")
    control_js = request.GET.get("control")
    unapproved_js = request.GET.get("unapproved")
    type_js = request.GET.get("type")
    range_js = request.GET.get("range")
    special_js = special_token_js if special_token_js else special_js

    total_debit = 0
    total_credit = 0
    info = None
    type = None
    
    journal_rows = []

    last_period, period_start, period_end = getPeriodRange(request,entity,period_js)
    entries_previous, entries_current = get_entries(request,entity,cutoff_js,fund_js,special_js,unapproved_js, period_start, period_end)
    
    account = fetchObject(account_js,accounts)
    if not account:
        return redirect(reverse("ledger_view"))
    
    if type_js:
        type = readToken(request,type_js)
        if not type in ["general","beginning","liquidation","cash","collection"]:
            bank = fetchObject(type,entity.banks,"token")
            type = f"banks|{bank}" if bank else None

    range_start,range_end = getCutoffRange(request,entity,(readToken(request,range_js) if range_js else None),period_start)
    if type:
        info = f"Ledger: {account.account_code} {account.account_name} - {range_start} to {range_end} ({getJournalLabel(request,entity,type)})"
    else:
        info = f"Ledger: {account.account_code} {account.account_name} - {range_start} to {range_end}"

    if account.account_type == "bank":
        control = fetchObject(control_js,banks) if control_js else None
        if control:
            current_totals = get_entries_3(request,entries_current,"bank",account,control)
        else:
            current_totals = get_entries_3(request,entries_current,"bank",account,None)
    elif account.account_type == "tax":
        control = fetchObject(control_js,taxes) if control_js else None
        if control:
            current_totals = get_entries_3(request,entries_current,"tax",account,control)
        else:
            current_totals = get_entries_3(request,entries_current,"tax",account,None)
    else:
        current_totals = get_entries_3(request,entries_current,"",account,None)

    total_debit,total_credit = get_journals(request,entity,account,journal_rows,current_totals,type,range_start,range_end)

    context = {
        "journals":journal_rows,
        "debit":total_debit,
        "credit":total_credit,
        "account": account_js,
        "range": range_js,
        "control": control_js,
        "special": special_js,
        "type":"ledger",
    }
    
    html_journal = render_to_string("ledger_panel_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})

def get_journals(request,entity,account,journal_rows,totals,type,range_start,range_end):
    account_token = str(account.token) if account else None
    journals = totals.get(account_token,{}) or {}
    
    journal_tokens = list(journals.keys())
    journal_map = {
        str(j.token): j
        for j in entity.journals.filter(token__in=journal_tokens)
    }
    journal_list = list(journal_map.values())

    debits = 0
    credits = 0
    if journals:
        engine_delete=DeleteEntry(request,entity)
        remove_map=engine_delete.process_bulk(journal_list)
        for journal, entries in journals.items():
            j = journal_map.get(str(journal))
            if not j:
                continue

            if type:
                if j.journal_type != type:
                    continue
            if range_start and range_end:
                if not (range_start <= j.journal_date <= range_end):
                    continue
        
            j.has_entries = False
            j.reload = "ledger"
            j.remove=remove_map.get(j.token,False)
            j.account = account_token

            j.debit = 0
            j.credit = 0
            if j.entries.filter(entry_remittance_type="dep").exists():
                j.dep = True
            if j.entries.filter(entry_remittance_type="col").exists():
                j.col = True

            for entry in entries:
                e = fetchObject(entry,entity.entries)
                if not e:
                    continue

                j.has_entries = True
                j.debit += e.entry_amount_debit or 0
                j.credit += e.entry_amount_credit or 0

            if j.has_entries:
                debits += j.debit
                credits += j.credit
                journal_rows.append(j)

    return debits,credits

def get_entries_tb(request,entity,cutoff_js,fund_js,special_js,unapproved_js,period_start,period_end,previous_1_period):
    entries = entity.entries.all()
    entries_current = []
    entries_p1 = []
    entries_previous_1 = []
    entries_p2 = []
    entries_previous_2 = []

    if not unapproved_js in ["true",True]:
        entries = entries.filter(entry_journal__journal_approved_status="approved")

    fund = fetchObject(fund_js,entity.funds)
    if fund:
        entries = entries.filter(entry_journal__journal_fund=fund)

    special = fetchObject(special_js,entity.specials)
    if special:
        entries = entries.filter(entry_special=special)


    if previous_1_period:
        entries_previous_2 = entries.filter(Q(entry_journal__journal_type="beginning") | Q(entry_journal__journal_date__lt=previous_1_period["start"]))

    entries_previous_1 = entries.filter(Q(entry_journal__journal_type="beginning") | Q(entry_journal__journal_date__lt=period_start))
    entries_current = entries.filter(entry_journal__journal_date__range=(period_start, period_end))

    if cutoff_js:
        try:
            cutoff = datetime.strptime(readToken(request,cutoff_js),"%Y-%m-%d").date()
            if cutoff:
                entries_current = entries_current.filter(entry_journal__journal_date__lte=cutoff)
                if previous_1_period:
                    cutoff_p1 = cutoff.replace(year=previous_1_period["year"])
                    entries_previous_1 = entries_previous_2.filter(Q(entry_journal__journal_type="beginning") | Q(entry_journal__journal_date__lte=cutoff_p1))
        except Exception:
            pass
            
    return entries_previous_2, entries_previous_1, entries_current

def get_entries(request,entity,cutoff_js,fund_js,special_js,unapproved_js,period_start,period_end):
    entries = entity.entries.all()
    entries_previous = []
    entries_current = []

    if not unapproved_js in ["true",True]:
        entries = entries.filter(entry_journal__journal_approved_status="approved")

    fund = fetchObject(fund_js,entity.funds)
    if fund:
        entries = entries.filter(entry_journal__journal_fund=fund)

    special = fetchObject(special_js,entity.specials)
    if special:
        entries = entries.filter(entry_special=special)

    entries_previous = entries.filter(Q(entry_journal__journal_type="beginning") | Q(entry_journal__journal_date__lt=period_start))
    entries_current = entries.filter(entry_journal__journal_date__range=(period_start, period_end))

    if cutoff_js:
        cutoff = readToken(request,cutoff_js)
        entries_current = entries_current.filter(entry_journal__journal_date__lte=cutoff)
    return entries_previous, entries_current

def get_entries_2(request,entries,t):
    if t == "tax":
        entry_list = (
            entries.filter(entry_tax__isnull=False)
            .values("entry_account_id", "entry_tax_id")
            .annotate(
                debit=Coalesce(Sum("entry_amount_debit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=50, decimal_places=2)),
                credit=Coalesce(Sum("entry_amount_credit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=50, decimal_places=2)),
            )
        )
    elif t == "bank":
        entry_list = (
            entries.filter(entry_bank__isnull=False)
            .values("entry_account_id", "entry_bank_id")
            .annotate(
                debit=Coalesce(Sum("entry_amount_debit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=50, decimal_places=2)),
                credit=Coalesce(Sum("entry_amount_credit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=50, decimal_places=2)),
            )
        )
    else:
        entry_list = (
            entries.filter(entry_tax__isnull=True, entry_bank__isnull=True)
            .values("entry_account_id")
            .annotate(
                debit=Coalesce(Sum("entry_amount_debit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=50, decimal_places=2)),
                credit=Coalesce(Sum("entry_amount_credit"), Value(Decimal("0.00")), output_field=DecimalField(max_digits=50, decimal_places=2)),
            )
        )

    return entry_list

def get_entries_3(request,entries,t,account,control):
    sessionGroupConcat()

    if t == "tax":
        entry_list = entries.filter(entry_tax__isnull=False,entry_account=account)
        if control:
            entry_list = entry_list.filter(entry_tax=control)
        entry_list = entry_list.values("entry_account_id","entry_tax_id","entry_journal_id").annotate(entry_ids=GroupConcat("token",distinct=True)).order_by(F("entry_journal__journal_date").asc(nulls_first=True),"entry_journal__journal_fund","entry_journal__journal_jev",)
    elif t == "bank":
        entry_list = entries.filter(entry_bank__isnull=False,entry_account=account)
        if control:
            entry_list = entry_list.filter(entry_bank=control)
        entry_list = entry_list.values("entry_account_id","entry_bank_id","entry_journal_id").annotate(entry_ids=GroupConcat("token",distinct=True)).order_by(F("entry_journal__journal_date").asc(nulls_first=True),"entry_journal__journal_fund","entry_journal__journal_jev",)
    else:
        entry_list = (entries.filter(entry_tax__isnull=True,entry_bank__isnull=True,entry_account=account).values("entry_account_id","entry_journal_id",).annotate(entry_ids=GroupConcat("token", distinct=True),)).order_by(F("entry_journal__journal_date").asc(nulls_first=True),"entry_journal__journal_fund","entry_journal__journal_jev",)

    result = defaultdict(lambda: defaultdict(list))

    for row in entry_list:
        if row["entry_ids"]:
            result[str(row["entry_account_id"])][str(row["entry_journal_id"])].extend(row["entry_ids"].split(","))

    return {acc: dict(journals) for acc, journals in result.items()}

def get_entries_4(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js):
    entries = entity.entries.all()
    
    entries_current = entries.none()
    entries_previous = entries.none()
    entries_previous_1 = entries.none()
    entries_previous_2 = entries.none()
    entries_beginning = entries.none()

    cutoff = None
    current_cutoff = None
    previous_cutoff = None
    if cutoff_js:
        try:
            cutoff = readToken(request,cutoff_js)
            current_cutoff = datetime.strptime(cutoff,"%Y-%m-%d").date()
            previous_cutoff = current_cutoff.replace(year=current_cutoff.year - 1)
        except Exception as e:
            cutoff = None
            current_cutoff = None
            previous_cutoff = None
    period = getCutoffPeriod(request,entity, cutoff)
    period_start, period_end, last_period, previous_1_period, previous_2_period = getPriorPrior2CurrentPeriod(request,entity,period)

    if not unapproved_js in ["true",True]:
        entries = entries.filter(entry_journal__journal_approved_status="approved")

    fund = fetchObject(fund_js,entity.funds)
    if fund:
        entries = entries.filter(entry_journal__journal_fund=fund)

    special = fetchObject(special_js,entity.specials)
    if special:
        entries = entries.filter(entry_special=special)

    if cutoff_js:
        try:
            cutoff = datetime.strptime(readToken(request,cutoff_js),"%Y-%m-%d").date()
        except Exception:
            cutoff = None

    entries_beginning = entries.filter(entry_journal__journal_type="beginning")

    if previous_2_period:
        entries_previous_2 = entries_beginning | entries.filter(entry_journal__journal_date__lte=previous_2_period["end"])
        entries_previous_1 = entries_previous_2 | entries.filter(entry_journal__journal_date__range=(previous_1_period["start"],previous_1_period["end"]))
    else:
        if previous_1_period:
            entries_previous_2 = entries_beginning
            entries_previous_1 = entries_previous_2 | entries.filter(entry_journal__journal_date__lte=previous_1_period["end"])
        else:
            entries_previous_1 = entries_beginning

    if previous_1_period:
        if cutoff:
            cutoff_p1 = cutoff.replace(year=previous_1_period["year"])
            entries_previous = entries.filter(entry_journal__journal_date__range=(previous_1_period["start"], cutoff_p1))
        else:
            entries_previous = entries.filter(entry_journal__journal_date__range=(previous_1_period["start"], previous_1_period["end"]))
            
    if cutoff:
        entries_current = entries.filter(entry_journal__journal_date__range=(period_start, cutoff))
    else:
        entries_current = entries.filter(entry_journal__journal_date__range=(period_start, period_end))

    return  entries_previous_2, entries_previous_1, entries_previous, entries_current, previous_cutoff, current_cutoff, last_period

def get_ledger(request,entity,banks,taxes,accounts,cumulative,period_js,cutoff_js,fund_js,special_js,control_js,unapproved_js,account):

    total_debit = 0
    total_credit = 0

    ledger_rows = []

    last_period, period_start, period_end = getPeriodRange(request,entity,period_js)
    cutoff_js = makeToken(request,str(period_end))
    previous_2,previous_1,previous,current,prev,curr,_=get_entries_4(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js)
    entries_previous = previous_1
    entries_current = current

    account.control_name = ""
    if account.account_type == "bank":
        control = fetchObject(control_js,banks) if control_js else None
        if control:
            account.control_name = str(control.bank_code) + " - " + str(control.bank_name)
            previous_totals = get_entries_2(request,entries_previous,"bank").filter(entry_account=account,entry_bank=control)
            current_totals = get_entries_3(request,entries_current,"bank",account,control)
        else:
            previous_totals = get_entries_2(request,entries_previous,"bank").filter(entry_account=account)
            current_totals = get_entries_3(request,entries_current,"bank",account,None)
        ctrl = control.token if control else ""
        prev_debit,prev_credit = get_balance_previous(request,entity,accounts,account,ledger_rows,previous_totals,total_debit,total_credit,period_start,cumulative,ctrl)
        get_balance_current(request,entity,account,ledger_rows,current_totals,total_debit,total_credit,prev_debit,prev_credit,period_start,period_end,cumulative,ctrl)
    elif account.account_type == "tax":
        control = fetchObject(control_js,taxes) if control_js else None
        if control:
            account.control_name = str(control.tax_code) + " - " + str(control.tax_name)
            previous_totals = get_entries_2(request,entries_previous,"tax").filter(entry_account=account,entry_tax=control)
            current_totals = get_entries_3(request,entries_current,"tax",account,control)
        else:
            previous_totals = get_entries_2(request,entries_previous,"tax").filter(entry_account=account)
            current_totals = get_entries_3(request,entries_current,"tax",account,None)
        ctrl = control.token if control else ""
        prev_debit,prev_credit = get_balance_previous(request,entity,accounts,account,ledger_rows,previous_totals,total_debit,total_credit,period_start,cumulative,ctrl)
        get_balance_current(request,entity,account,ledger_rows,current_totals,total_debit,total_credit,prev_debit,prev_credit,period_start,period_end,cumulative,ctrl)
    else:
        previous_totals = get_entries_2(request,entries_previous,"")
        current_totals = get_entries_3(request,entries_current,"",account,None)
        prev_debit,prev_credit = get_balance_previous(request,entity,accounts,account,ledger_rows,previous_totals,total_debit,total_credit,period_start,cumulative,"")
        get_balance_current(request,entity,account,ledger_rows,current_totals,total_debit,total_credit,prev_debit,prev_credit,period_start,period_end,cumulative,"")

    return ledger_rows

def get_balance_previous(request,entity,accounts,account,ledger_rows,totals,total_debit,total_credit,period_start,cumulative,ctrl):
    normal_balance = account.account_balance if account else None
    beginning_debit = 0
    beginning_credit = 0
    for t in totals:
        account_token = None
        acc_id = t["entry_account_id"]
        debit = t["debit"]
        credit = t["credit"]
        i = fetchObject(acc_id,accounts)
        if not i:
            continue
        if account.account_nominal == "nominal":
            continue
        if i.account_nominal == "nominal":
            if i.account_class == "oci":
                oci = fetchObject(i.account_type,accounts)
                account_token = oci.token if oci else SuspenseAccount(request).token
            else:
                account_token = cumulative.token
        
        if not account_token:
            account_token = i.token

        if account.token != account_token:
            continue

        beginning_debit += debit
        beginning_credit += credit


    dr, cr, p_dr, p_cr = balance_helper(normal_balance,beginning_debit,beginning_credit)
    total_debit = dr
    total_credit = cr
    
    if normal_balance == "debit":
        balance = total_debit - total_credit
        if balance > 0:
            prev_debit = abs(balance)
            prev_credit = 0
        elif balance < 0:
            prev_debit = 0
            prev_credit = abs(balance)
        else:
            prev_debit = 0
            prev_credit = 0
    elif normal_balance == "credit":
        balance = total_credit - total_debit
        if balance > 0:
            prev_debit = 0
            prev_credit = abs(balance)
        elif balance < 0:
            prev_debit = abs(balance)
            prev_credit = 0
        else:
            prev_debit = 0
            prev_credit = 0
    else:
        balance = 0
        prev_debit = 0
        prev_credit = 0

    ledger_rows.append({
        "row_type": "beginning",
        "type": "",
        "account_token": str(account.token),
        "control_token": ctrl,
        "date": "",
        "date_token": "",
        "description": "Beginning Balance - " + str(period_start.strftime("%B %d, %Y")),
        "special_code": "",
        "special_token": "",
        "debit": total_debit,
        "credit": total_credit,
        "net": balance,
    })

    return prev_debit,prev_credit

def get_balance_current(request,entity,account,ledger_rows,totals,total_debit,total_credit,prev_debit,prev_credit,period_start,period_end,cumulative,ctrl):
    account_token = str(account.token) if account else None
    normal_balance = account.account_balance if account else None
    journals = totals.get(account_token,{}) or {}

    journal_tokens = list(journals.keys())
    journal_map = {
        str(j.token): j
        for j in entity.journals.filter(token__in=journal_tokens)
    }
    ins = 0
    cutoffs = sorted(
        [c for c in entity.cutoffs_all if period_start <= c["date"] <= period_end],
        key=lambda c: c["date"]
    )
        
    journal_cutoffs = {i: [] for i in range(len(cutoffs))}

    entry_map = {}
    all_entry_tokens = set()

    if journals:
        for journal,entries in journals.items():
            j = journal_map.get(str(journal))
            if not j:
                continue
            journal_date = j.journal_date

            if journal_date is None:
                continue
            
            if journal_date < period_start or journal_date > period_end:
                continue
                
            entry_tokens = {str(entry) for entry in entries}            
            all_entry_tokens.update(entry_tokens)

            for index,c in enumerate(cutoffs):
                if journal_date <= c["date"]:
                    journal_cutoffs[index].append((j,str(journal)))
                    break

    if all_entry_tokens:
        all_entries = entity.entries.filter(token__in=all_entry_tokens)
        for e in all_entries:
            entry_map.setdefault(str(e.entry_journal_id),[]).append(e)

    for index,c in enumerate(cutoffs):
        debits = 0
        credits = 0
        types = {}

        try:
            dateformat=c["date"].strftime("%B %d, %Y")
        except Exception:
            dateformat=c["date"]
        for j,journal in journal_cutoffs[index]:
            entries = entry_map.get(journal, [])
            for e in entries:
                debit = e.entry_amount_debit or 0
                credit = e.entry_amount_credit or 0
                special_token = str(e.entry_special_id)

                if j.journal_type not in types:
                    types[j.journal_type] = {
                        "type":j.journal_type,
                        "specials":{}
                    }

                if special_token not in types[j.journal_type]["specials"]:
                    types[j.journal_type]["specials"][special_token] = {
                        "special":special_token,
                        "debit":0,
                        "credit":0
                    }

                types[j.journal_type]["specials"][special_token]["debit"] += debit
                types[j.journal_type]["specials"][special_token]["credit"] += credit

        for t,tt in types.items():
            description = None

            if tt["type"] == "general":
                type = makeToken(request,"general")
                description = "General Journal"

            elif tt["type"] == "liquidation":
                type = makeToken(request,"liquidation")
                description = "Liquidation Journal"

            elif tt["type"] == "cash":
                type = makeToken(request,"cash")
                description = "Cash Disbursement Journal"

            elif tt["type"] == "collection":
                type = makeToken(request,"collection")
                description = "Collections and Deposits Journal"

            else:
                if tt["type"]:
                    bank = fetchObject(tt["type"],entity)
                    type = makeToken(request,str(bank.token)) if bank else None
                    description = "Check Disbursement Journal - " + bank.bank_name if bank else None

            for s,ss in tt["specials"].items():
                debit = ss["debit"]
                credit = ss["credit"]

                if debit == 0 and credit == 0:
                    continue

                debits += debit
                credits += credit

                ledger_rows.append({
                    "row_type":"current",
                    "type":type,
                    "account_token":account_token,
                    "control_token":ctrl,
                    "date":dateformat,
                    "date_token":makeToken(request,str(c["date"])),
                    "description":description,
                    "special_code":fetchObject(ss["special"],entity.specials,"special_code"),
                    "special_token":ss["special"],
                    "debit":debit,
                    "credit":credit,
                    "net":"",
                })

        if debits == 0 and credits == 0:
            ledger_rows.append({
                "row_type":"empty",
                "type":"",
                "account_token":account_token,
                "control_token":ctrl,
                "date":dateformat,
                "date_token":"",
                "description":"No transaction",
                "special_code":"",
                "special_token":"",
                "debit":0,
                "credit":0,
                "net":"",
            })

        if ins == 0:
            debits += prev_debit
            credits += prev_credit
            ins = 1

        total_debit += debits
        total_credit += credits

        if normal_balance == "debit":
            balance = total_debit - total_credit
        elif normal_balance == "credit":
            balance = total_credit - total_debit
        else:
            balance = 0

        ledger_rows.append({
            "row_type":"balance",
            "type":"",
            "account_token":account_token,
            "control_token":ctrl,
            "date":"",
            "date_token":makeToken(request,str(c["date"])),
            "description":"Balance ended as of " + str(c["date"].strftime("%B %d, %Y")),
            "special_code":"",
            "special_token":"",
            "debit":total_debit,
            "credit":total_credit,
            "net":balance,
        })

        if c.get("last"):
            break

    return total_debit,total_credit

def get_balance2(request,entity,period_start,period_end,account,control,special,journals,cumulative):
    normal_balance = account.account_balance if account else None
    account_token = None
    special_token = None
    control_token = None
    ledger_rows = []
    start_cutoff = period_start

    if hasattr(entity, "cutoffs_all"):
        beginning_debit = 0
        beginning_credit = 0
        running_debit = 0
        running_credit = 0
        balance = 0
        
        for j in journals:
            info = JournalInfo(entity).get_info(j)

            if info["date"] >= period_start:
                continue

            if info["date"] < period_start:
                rows = JournalEntry(request,entity).process(j)
                for i in rows:     
                    debit = i.debit or 0
                    credit = i.credit or 0
                    if special:
                        if not i.special or i.special.token != special.token:
                            continue

                    if account:
                        ex_token = None
                        if i.account.account_nominal == "nominal":
                            if i.account.account_class == "oci":
                                oci = fetchObject(i.account.account_type,entity.accounts)
                                ex_token = oci if oci else SuspenseAccount(request)
                            else:
                                ex_token = cumulative
                        else:
                            ex_token = i.control
                        
                        if not ex_token or ex_token.token != account.token:
                            continue
                        account_token = str(ex_token.token)

                    if control:
                        if not i.control_sub.token == control.token:
                            continue
                        control_token = str(i.control_sub.token)
                    
                    beginning_debit += debit
                    beginning_credit += credit

        dr, cr, p_dr, p_cr = balance_helper(normal_balance,beginning_debit,beginning_credit)
        running_debit = dr
        running_credit = cr

        if account.account_type == "bank":
            ctrl = f"banks|{control_token}"
        elif account.account_type == "taxes":
            ctrl = f"taxes|{control_token}"
        else:
            ctrl = ""
        ledger_rows.append({
            "row_type": "beginning",
            "type": "",
            "account_token": account_token,
            "control_token": ctrl,
            "date": "",
            "date_token": "",
            "description": "Beginning Balance - " + str(period_start.strftime("%B %d, %Y")),
            "special_code": "",
            "special_token": "",
            "debit": running_debit,
            "credit": running_credit,
            "net": balance,
        })
        for c in entity.cutoffs_all:
            if not (period_start <= c["date"] <= period_end):
                continue
            total_debit = 0
            total_credit = 0
            types = {}
            for j in journals:
                info = JournalInfo(entity).get_info(j)
                if info["date"] > period_end:
                    continue

                if info["date"] < period_start:
                    continue

                if info["date"] < start_cutoff:
                    continue

                if info["date"] > c["date"]:
                    continue

                if j.journal_type == "beginning":
                    continue

                rows = JournalEntry(request,entity).process(j)
                for i in rows:      
                    debit = i.debit or 0
                    credit = i.credit or 0
                    if special:
                        if not i.special or i.special.token != special.token:
                            continue
                    special_token = str(i.special.token)

                    if account:
                        if not i.account or i.account.token != account.token:
                            continue
                        account_token = str(i.account.token)
                        
                    if control:
                        if not i.control_sub or i.control_sub.token != control.token:
                            continue
                        control_token = str(i.control_sub.token)
                    
                    if not j.journal_type in types:
                        types[j.journal_type] = {"type":j.journal_type,"specials": {}}
                    
                    if not special_token in types[j.journal_type]["specials"]:
                        types[j.journal_type]["specials"][special_token] = {"special": special_token,"debit":0, "credit": 0}

                    types[j.journal_type]["specials"][special_token]["debit"] += debit
                    types[j.journal_type]["specials"][special_token]["credit"] += credit

            for t, tt in types.items():
                description = None
                if tt["type"] == "general":
                    type = makeToken(request,"general")
                    description = "General Journal"
                elif tt["type"] == "liquidation":
                    type = makeToken(request,"liquidation")
                    description = "Liquidation Journal"
                elif tt["type"] == "cash":
                    type = makeToken(request,"cash")
                    description = "Cash Disbursement Journal"
                elif tt["type"] == "collection":
                    type = makeToken(request,"collection")
                    description = "Collections and Deposits Journal"
                else:
                    if tt["type"]:
                        bank = fetchObject(tt["type"],entity.banks)
                        type = makeToken(request,str(bank.token)) if bank else None
                        description = "Check Disbursement Journal " + bank.bank_name if bank else None

                for s, ss in tt["specials"].items():
                    debit = ss["debit"]
                    credit = ss["credit"]

                    if debit == 0 and credit == 0:
                        continue

                    total_debit += debit
                    total_credit += credit

                    if account.account_type == "bank":
                        ctrl = f"banks|{control_token}"
                    elif account.account_type == "taxes":
                        ctrl = f"taxes|{control_token}"
                    else:
                        ctrl = ""
                    
                    ledger_rows.append({
                        "row_type": "current",
                        "type": type,
                        "account_token": account_token,
                        "control_token": ctrl,
                        "date": c["date"],
                        "date_token": makeToken(request,str(c["date"])),
                        "description": description,
                        "special_code": fetchObject(ss["special"],entity.specials,"special_code"),
                        "special_token": ss["special"],
                        "debit": debit,
                        "credit": credit,
                        "net": "",
                    })
                    
            if normal_balance == "debit":
                balance = total_debit - total_credit
            elif normal_balance == "credit":
                balance = total_credit - total_debit

            running_debit += total_debit
            running_credit += total_credit

            if account.account_type == "bank":
                ctrl = f"banks|{control_token}"
            elif account.account_type == "taxes":
                ctrl = f"taxes|{control_token}"
            else:
                ctrl = ""
                
            if total_debit == 0 and total_credit == 0:
                ledger_rows.append({
                    "row_type": "empty",
                    "type": "",
                    "account_token": account_token,
                    "control_token": ctrl,
                    "date": c["date"],
                    "date_token": "",
                    "description": "No transaction",
                    "special_code": "",
                    "special_token": "",
                    "debit": 0,
                    "credit": 0,
                    "net": "",
                })
            
            if normal_balance == "debit":
                balance = running_debit - running_credit
            elif normal_balance == "credit":
                balance = running_credit - running_debit
            
            ledger_rows.append({
                "row_type": "balance",
                "type": "",
                "account_token": account_token,
                "control_token": ctrl,
                "date": "",
                "date_token": makeToken(request,str(c["date"])),
                "description": "Balance ended as of " + str(c["date"].strftime("%B %d, %Y")),
                "special_code": "",
                "special_token": "",
                "debit": running_debit,
                "credit": running_credit,
                "net": balance,
            })

            start_cutoff = c["date"] + timedelta(days=1)

    return ledger_rows

def balance_helper(normal,debit,credit,p_debit=0,p_credit=0):
    balance = 0
    net_debit = 0
    net_credit = 0
    if normal == "debit":
        balance = debit - credit
        if balance > 0:
            net_debit = abs(balance)
            net_credit = 0
        else:
            net_debit = 0
            net_credit = abs(balance)
    elif normal == "credit":
        balance = credit - debit
        if balance > 0:
            net_debit = 0
            net_credit = abs(balance)
        else:
            net_debit = abs(balance)
            net_credit = 0
    else:
        net_debit = debit
        net_credit = credit

    return net_debit, net_credit, p_debit, p_credit

def get_balance(request,entity,accounts_map,banks_map,taxes_map,account_map,account_list,control_list,control_map,totals,period,cumulative,type,closing=False):

    for t in totals:
        account_token = None
        acc_id = str(t["entry_account_id"])
        debit = t["debit"]
        credit = t["credit"]
        
        i = accounts_map.get(acc_id)
        if not i:
            continue

        if period == "previous" or closing in ["true",True]:
            if i.account_nominal == "nominal":
                if i.account_class == "oci":
                    oci = accounts_map.get(str(i.account_type))
                    account_token = oci.token if oci else SuspenseAccount(request).token
                else:
                    account_token = cumulative.token
        
        if not account_token:
            account_token = i.token
        
        acc = accounts_map.get(str(account_token))
        if acc:
            key = str(account_token)
            account = account_map.get(key)
            
            if not account:
                acc.debit = 0
                acc.credit = 0
                account = acc
                account_list.append(account)
                account_map[key] = account

            account.debit += debit
            account.credit += credit
            if type == "bank":
                control_token = str(t["entry_bank_id"])
                if control_token: add_control_entry(entity,control_list,control_map,account,control_token,debit,credit,"bank",period)
            elif type == "tax":
                control_token = str(t["entry_tax_id"])
                if control_token: add_control_entry(entity,control_list,control_map,account,control_token,debit,credit,"tax",period)
                
def add_control_entry(entity,control_list,control_map,account,control_token,debit,credit,type_,period):
    if account:
        key = (str(account.token),control_token)
        existing = control_map.get(key)

        if existing:
            existing["debit"] += debit
            existing["credit"] += credit
            existing["period"] = period
        else:
            existing = {
                "account_token": str(account.token),
                "control_token": control_token,
                "period": period,
                "balance": account.account_balance,
                "type": type_,
                "control_name": "",
                "control_code": "",
                "debit": debit,
                "credit": credit,
                "net_debit": 0,
                "net_credit": 0
            }

            control_list.append(existing)
            control_map[key] = existing