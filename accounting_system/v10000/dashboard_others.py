from calendar import monthrange
from collections import defaultdict
from datetime import date,datetime
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Sum, Value, DecimalField,IntegerField, Value, Case, When
from django.db.models.deletion import ProtectedError
from django.db.models.functions import Coalesce, Cast, Trim
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from .forms_subsidiary import item_add
from .journal_engine import JournalInfo,MainInfo
from .dashboard_logs import create_log
from .static_others import AMORTIZATION_FREQUENCY,AMORTIZATION_METHOD
from .utils.decorators import rate_limit,perm_required
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getPeriodRange,getCutoffPeriod,safeGet,decimalGet,getLockedDate
from .unified_functions_main import getListAccounts,getListNames,getList,getListOffices,getListTaxNames,getListAccountableNames
import json

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_view(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    sort_js = request.GET.get("sorts")
    period_js = request.GET.get("periods")
    fund_js = request.GET.get("funds")
    account_js = request.GET.get("accounts")
    tax_js = request.GET.get("taxes")
    special_js = request.GET.get("specials")
    accountable_js = request.GET.get("accountable")   
    unapproved_js = request.GET.get("unapproved")   
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","specials","accounts","taxes"])

    accounts = accounts.filter(account_type=other)
    p_checked = True
    if other == "tax":
        p_checked = permCheck(request, "tax_view")
        if p_checked is not True:
            return p_checked 
        title = "Taxes"
        fieldItems, last_period = other_helper(request,entity,other,taxes,tax_js,period_js,fund_js,special_js,unapproved_js)
    elif other == "accountable":
        p_checked = permCheck(request, "accountable_view")
        if p_checked is not True:
            return p_checked
        title = "Accountabilities"
        fieldItems, last_period = other_helper_v3(request,entity,other,period_js,fund_js,special_js,unapproved_js)
    elif other == "subsidiary":
        p_checked = permCheck(request, "subsidiary_view")
        if p_checked is not True:
            return p_checked
        title = "Subsidiaries"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "inventory":
        p_checked = permCheck(request, "inventory_view")
        if p_checked is not True:
            return p_checked 
        title = "Inventories"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "property_inv":
        p_checked = permCheck(request, "property_inv_view")
        if p_checked is not True:
            return p_checked 
        title = "Investment Properties"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "property":
        p_checked = permCheck(request, "property_view")
        if p_checked is not True:
            return p_checked 
        title = "Property, Plant, and Equipments"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "intangible":
        p_checked = permCheck(request, "intangible_view")
        if p_checked is not True:
            return p_checked 
        title = "Intangibles"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "bio":
        p_checked = permCheck(request, "bio_view")
        if p_checked is not True:
            return p_checked 
        title = "Biological Assets"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "progress":
        p_checked = permCheck(request, "progress_view")
        if p_checked is not True:
            return p_checked 
        title = "Construction in Progress"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
    elif other == "others":
        p_checked = permCheck(request, "others_view")
        if p_checked is not True:
            return p_checked 
        title = "Other Assets"
        fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)

    breadcrumbs = updateBreadcrumbs(request, title, url=reverse('other_view',args=[other]))

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
            html_body = render_to_string("other_panel_list.html", {"fieldItems": fieldItems,"taxes":taxes,"other": other}, request=request)
            return JsonResponse({"html_body": html_body})
    
    return render(request, 'other_panel.html', {
        "title": title, 
        "other": other,
        "accounts": accounts,
        "fieldItems": fieldItems,
        "taxes": taxes,
        "funds": funds,
        "specials": specials,
        "periods": entity.periods,
        "period": last_period["year"] if last_period else None,
        'breadcrumbs': breadcrumbs,
        'year': now().year,
    })

def other_helper(request,entity,other,taxes,tax_js,period_js,fund_js,special_js,unapproved_js): 
    last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

    tax = fetchObject(tax_js,taxes)
    if not tax:
        return [], last_period
    taxes = taxes.filter(pk=tax.pk)

    tax_types = taxes.values_list("token", flat=True)

    entries = get_entries2(request, entity, entity.entries, fund_js, special_js, unapproved_js)
    entries = entries.filter(Q(entry_journal__journal_type="beginning") | Q(entry_journal__journal_date__lte=period_end))
    entries = entries.filter(entry_tax__in=tax_types).order_by("entry_tax_name")
    data_map = defaultdict(list)
    for s in entries:
        data_map[s.entry_tax_id].append(s)

    tax_totals = (
        entries
        .annotate(
            tax_name_clean=Trim("entry_tax_name")
        )
        .values(
            "tax_name_clean",
            "entry_tax_id",
            "entry_account_id"
        ).annotate(
            debit=Coalesce(Sum("entry_amount_debit"), Decimal("0.00")),
            credit=Coalesce(Sum("entry_amount_credit"), Decimal("0.00")),
        )
    )

    tax_totals_map = defaultdict(lambda: {
        "debit": Decimal("0.00"),
        "credit": Decimal("0.00"),
    })

    for t in tax_totals:
        key = (t["tax_name_clean"],t["entry_tax_id"],t["entry_account_id"])

        tax_totals_map[key]["debit"] += t["debit"]
        tax_totals_map[key]["credit"] += t["credit"]

    for a in taxes:
        datas = data_map.get(a.token, [])
        data_list = {}

        for s in datas:
            tax_name = s.entry_tax_name

            if tax_name not in data_list:
                data_list[tax_name] = {
                    "entry_tax_name": tax_name,
                    "debit": Decimal("0.00"),
                    "credit": Decimal("0.00"),
                    "balance": Decimal("0.00"),
                }

        for tax_name in data_list:
            for (name, tax_id, account_id), t in tax_totals_map.items():

                if name != tax_name:
                    continue

                if tax_id != a.token:
                    continue

                data_list[tax_name]["debit"] += t["debit"]
                data_list[tax_name]["credit"] += t["credit"]

                account_balance = fetchObject(account_id,entity.accounts,"account_balance")

                if account_balance == "credit":
                    data_list[tax_name]["balance"] = (
                        data_list[tax_name]["credit"]
                        - data_list[tax_name]["debit"]
                    )
                else:
                    data_list[tax_name]["balance"] = (
                        data_list[tax_name]["debit"]
                        - data_list[tax_name]["credit"]
                    )

        a.data_list = list(data_list.values())

    a.balance = sum(
        (item["balance"] for item in a.data_list),
        Decimal("0.00")
    )
        
    return taxes, last_period

def other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js,month_end=None):
    last_period, period_start, period_end = getPeriodRange(request,entity,period_js)
    account = fetchObject(account_js,accounts)
    if not account:
        return [], last_period
    accounts = accounts.filter(pk=account.pk)

    if sort_js == "name":
        data = entity.fields.all().order_by(Case(When(status="disabled", then=Value(1)),default=Value(0),output_field=IntegerField(),),"name","code",)
    else:
        data = entity.fields.all().order_by(Case(When(status="disabled", then=Value(1)),default=Value(0),output_field=IntegerField(),),"code","name",)

    sub_accounts = account.sub_accounts.all()
    children_map = defaultdict(list)

    for sub in sub_accounts:
        children_map[sub.sub_account_id].append(sub)

    data_map = defaultdict(list)
    for s in data:
        if s.sub_account_id:
            data_map[("sub", s.sub_account_id)].append(s)
        else:
            data_map[("account", s.account_id)].append(s)

    entries = entity.entries.filter(Q(entry_account__account_type=other) | Q(entry_account__account_parent__account_type=other))
    entries = get_entries2(request, entity, entries, fund_js, special_js, unapproved_js)
    entries = entries.filter(Q(entry_journal__journal_type="beginning") | Q(entry_journal__journal_date__lte=period_end))
    if account.account_nominal == "nominal":
        entries = entries.filter(entry_journal__journal_date__gte=period_start)
    if month_end:
        entries.filter(entry_journal__journal_date__lte=month_end)
    entries = entries.filter(entry_control_id__in=data.values_list("token", flat=True))

    account_totals = entries.values(
        "entry_control_id",
        "entry_control_type",
        "entry_control_life",
        "entry_control__status",
        "entry_account_id",
        "entry_account__account_type",
        "entry_account__account_parent_id",
    ).annotate(
        quantity=Coalesce(Sum(Cast("entry_control_quantity", IntegerField())),Value(0)),
        debit=Coalesce(Sum("entry_amount_debit"), Decimal("0.00")),
        credit=Coalesce(Sum("entry_amount_credit"), Decimal("0.00")),
    )

    account_totals_map = defaultdict(lambda: {
        "quantity": 0,
        "debit": Decimal("0.00"),
        "credit": Decimal("0.00"),
        "account_type": None,
    })

    for t in account_totals:
        if t["entry_account__account_type"] in ["adjunct","contra","contra_dep","contra_imp","contra_ada"]:
            acc = t["entry_account__account_parent_id"]
        else:
            acc = t["entry_account_id"]

        key = (t["entry_control_id"], acc, t["entry_control_type"])

        if t["debit"] > 0:
            account_totals_map[key]["quantity"] += t["quantity"]

        if t["credit"] > 0:
            account_totals_map[key]["quantity"] -= t["quantity"]

        account_totals_map[key]["debit"] += t["debit"]
        account_totals_map[key]["credit"] += t["credit"]
        account_totals_map[key]["status"] = t["entry_control__status"]
        account_totals_map[key]["control_type"] = t["entry_control_type"]
        account_totals_map[key]["control_life"] = t["entry_control_life"]
        account_totals_map[key]["account_type"] = t["entry_account__account_type"]
        account_totals_map[key]["account_main"] = t["entry_account_id"]


    def process_account_fields(target_account,field_list):
        unit = cost = imp = dep = ada = adjustment = contra = adjunct = debit = credit = Decimal("0.00")
        quantity = 0

        for s in field_list:
            s.total = s.unit = s.cost = s.impairment = s.depreciation = s.ada = s.adjustment = s.debit = s.credit = Decimal("0.00")
            s.quantity = s.used_life = 0

            for (control_id, account_id, control_type), t in account_totals_map.items():
                if control_id != s.token:
                    continue
                
                account_type = t["account_type"]
                account_main = t["account_main"]
                control_life = t["control_life"] or 0
                try:
                    control_life = int(control_life)
                except Exception:
                    control_life = 0

                if account_type not in [other, "contra", "contra_imp", "contra_dep", "contra_ada", "adjunct"]:
                    continue

                quantity = t["quantity"]
                s.status = t["status"]

                if account_type == other:
                    acc = fetchObject(account_id,entity.accounts)
                    if not acc:
                        continue
                    if acc.account_balance != "debit":
                        amount = t["credit"] - t["debit"]
                    else:
                        amount = t["debit"] - t["credit"]
                else:
                    acc = fetchObject(account_main,entity.accounts)
                    if not acc:
                        continue
                    if not acc.account_parent_id == account_id:
                        continue
                    if acc.account_balance != "debit":
                        amount = t["credit"] - t["debit"]

                if account_type == other:
                    if control_type == "recognition":
                        s.cost += amount
                    else:
                        s.adjustment += amount
                    s.quantity += quantity
                elif account_type == "contra":
                    contra += amount
                    s.adjustment += amount
                elif account_type == "contra_imp":
                    if other == "inventory":
                        s.adjustment += amount
                    else:
                        s.impairment += amount
                elif account_type == "contra_dep":
                    if amount < 0:
                        s.used_life -= control_life
                    else:
                        s.used_life += control_life
                    if other == "subsidiary":
                        s.adjustment += amount
                    elif other == "inventory":
                        s.adjustment += amount
                    else:
                        s.depreciation += amount
                elif account_type == "contra_ada":
                    if other == "subsidiary":
                        s.ada += amount
                    elif other == "inventory":
                        s.adjustment += amount
                    else:
                        s.adjustment += amount
                elif account_type == "adjunct":
                    adjunct += amount
                    s.adjustment += amount

                s.debit += t["debit"]
                s.credit += t["credit"]

            s.total = (s.cost + s.adjustment)
            s.accumulated = (- s.impairment - s.depreciation - s.ada)
            s.addition = (adjunct - contra)
            s.balance = (s.cost + s.adjustment - s.impairment - s.depreciation - s.ada - contra + adjunct)
            if s.quantity and other == "inventory":
                s.unit += s.balance / s.quantity

            if not s.status == "disabled" or not s.balance == 0:
                debit += s.debit
                credit += s.credit
                cost += s.cost
                imp += s.impairment
                dep += s.depreciation
                ada += s.ada
                adjustment += s.adjustment

        target_account.cost = cost
        target_account.debit = debit
        target_account.credit = credit
        target_account.impairment = imp
        target_account.depreciation = dep
        target_account.ada = ada
        target_account.adjustment = adjustment
        target_account.accumulated = (- imp - dep - ada)
        target_account.addition = adjunct - contra
        target_account.balance = cost + adjustment - imp - dep - ada - contra + adjunct

        return {"cost": cost,"debit": debit,"credit": credit,"impairment": imp,"depreciation": dep,"ada": ada,"adjustment": adjustment,"quantity": quantity,"contra": contra,"adjunct": adjunct,"balance": target_account.balance}

    for a in accounts:
        a.data_list = data_map.get(("account", a.pk), [])
        a.sub_accounts_list = children_map.get(a.pk, [])
        direct_totals = process_account_fields(a,a.data_list)
        
        sub_unit = sub_cost = sub_imp = sub_dep = sub_ada = sub_adjustment = sub_contra = sub_adjunct = sub_debit = sub_credit = Decimal("0.00")
        sub_quantity = 0

        for sub in a.sub_accounts_list:
            sub.data_list = data_map.get(("sub", sub.pk), [])
            sub_totals = process_account_fields(sub,sub.data_list)
            sub_cost += sub_totals["cost"]
            sub_debit += sub_totals["debit"]
            sub_credit += sub_totals["credit"]
            sub_imp += sub_totals["impairment"]
            sub_dep += sub_totals["depreciation"]
            sub_ada += sub_totals["ada"]
            sub_adjustment += sub_totals["adjustment"]
            sub_quantity += sub_totals["quantity"]
            sub_contra += sub_totals["contra"]
            sub_adjunct += sub_totals["adjunct"]

        a.cost = (direct_totals["cost"] + sub_cost)
        a.debit = (direct_totals["debit"] + sub_debit)
        a.credit = (direct_totals["credit"] + sub_credit)
        a.impairment = ( direct_totals["impairment"] + sub_imp)
        a.depreciation = (direct_totals["depreciation"] + sub_dep)
        a.ada = (direct_totals["ada"]+ sub_ada)
        a.adjustment = (direct_totals["adjustment"] + sub_adjustment)
        a.quantity = (direct_totals["quantity"] + sub_quantity)
        a.contra = (direct_totals["contra"] + sub_contra)
        a.adjunct = (direct_totals["adjunct"] + sub_adjunct)
        a.total = (a.cost + a.adjustment)
        a.accumulated = (- a.impairment - a.depreciation - a.ada)
        a.addition = (a.adjunct - a.contra)
        a.balance = (a.cost + a.adjustment - a.impairment - a.depreciation - a.ada - a.contra + a.adjunct)
    return accounts, last_period

def other_helper_v3(request,entity,other,period_js,fund_js,special_js,unapproved_js): 
    last_period, period_start, period_end = getPeriodRange(request,entity,period_js)
    accountable = getListAccountableNames(request,entity)
    for a in accountable:
        a.token = makeToken(request,a.name)

    return accountable, last_period
    
def get_entries(request,entity,other,other_item,last_period,period_start,period_end,fund_js,special_js,unapproved_js,ignore_period_start=False):
    item_rows = []
    entries = other_item.entries.filter(Q(entry_account__account_type=other) | Q(entry_account__account_parent__account_type=other))
    entries = get_entries2(request,entity,entries,fund_js,special_js,unapproved_js)
    ignore_period_start = True if ignore_period_start in ["true",True] else False

    beginning = 0
    beginning_debit = 0
    beginning_credit = 0
    beginning_adjustment = 0
    beginning_impairment = 0
    beginning_doubtful = 0
    balance = 0
    t_debit = 0
    t_credit = 0
    t_adjustment = 0
    t_impairment = 0
    t_doubtful = 0
    ins = 0
    if not ignore_period_start:
        beginning_i = {"token":"beginning","account":"","journal":"","fund":"","special":"","date":"","jev":"Beginning Balance","particulars":"","debit":0,"credit":0,"impairment":0,"doubtful":0,"adjustment":0,"balance":0}
        item_rows.append(beginning_i)
    for e in entries:
        j = e.entry_journal
        i = {"token":"","account":"","journal":"","fund":"","special":"","date":"","jev":"","particulars":"","debit":0,"credit":0,"impairment":0,"doubtful":0,"adjustment":0,"balance":0}
        if not j:
            continue
        info = JournalInfo(entity).get_info(j)
        if not ignore_period_start:
            if info["date"] < period_start or info["type"] == "beginning":
                if e.entry_control.account == e.entry_account:
                    beginning_debit += e.entry_amount_debit
                    beginning_credit += e.entry_amount_credit
                    if e.entry_account.account_balance == "debit":
                        beginning += e.entry_amount_debit - e.entry_amount_credit
                    elif e.entry_account.account_balance == "credit":
                        beginning += e.entry_amount_credit - e.entry_amount_debit            
                if e.entry_account.account_type == "adjunct" and e.entry_account.account_parent == e.entry_control.account:
                    if e.entry_account.account_balance == "debit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_adjustment += e.entry_amount_credit - e.entry_amount_debit
                        beginning += e.entry_amount_debit - e.entry_amount_credit
                    elif e.entry_account.account_balance == "credit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_adjustment += e.entry_amount_debit - e.entry_amount_credit
                        beginning += e.entry_amount_credit - e.entry_amount_debit
                if e.entry_account.account_type == "contra" and e.entry_account.account_parent == e.entry_control.account:
                    if e.entry_account.account_balance == "debit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_adjustment += e.entry_amount_debit - e.entry_amount_credit
                        beginning += e.entry_amount_credit - e.entry_amount_debit
                    elif e.entry_account.account_balance == "credit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_adjustment += e.entry_amount_credit - e.entry_amount_debit
                        beginning += e.entry_amount_debit - e.entry_amount_credit
                if e.entry_account.account_type == "contra_imp" and e.entry_account.account_parent == e.entry_control.account:
                    if e.entry_account.account_balance == "debit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_impairment += e.entry_amount_debit - e.entry_amount_credit
                        beginning += e.entry_amount_credit - e.entry_amount_debit
                    elif e.entry_account.account_balance == "credit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_impairment += e.entry_amount_credit - e.entry_amount_debit
                        beginning += e.entry_amount_debit - e.entry_amount_credit
                if e.entry_account.account_type == "contra_dep" and e.entry_account.account_parent == e.entry_control.account:
                    if e.entry_account.account_balance == "debit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_adjustment += e.entry_amount_debit - e.entry_amount_credit
                        beginning += e.entry_amount_credit - e.entry_amount_debit
                    elif e.entry_account.account_balance == "credit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_adjustment += e.entry_amount_credit - e.entry_amount_debit
                        beginning += e.entry_amount_debit - e.entry_amount_credit
                if e.entry_account.account_type == "contra_ada" and e.entry_account.account_parent == e.entry_control.account:
                    if e.entry_account.account_balance == "debit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_doubtful += e.entry_amount_debit - e.entry_amount_credit
                        beginning += e.entry_amount_credit - e.entry_amount_debit
                    elif e.entry_account.account_balance == "credit":
                        if e.entry_control.account_imp == e.entry_account:
                            beginning_doubtful += e.entry_amount_credit - e.entry_amount_debit
                        beginning += e.entry_amount_debit - e.entry_amount_credit

                balance = beginning
                continue
        if info["date"] > period_end:
            continue
        i["token"] = str(e.token)
        i["account"] = str(e.entry_account_id)
        i["journal"] = str(e.entry_journal_id)
        i["fund"] = e.entry_journal.journal_fund
        i["special"] = e.entry_special
        i["date"] = e.entry_journal.journal_date
        i["jev"] = e.entry_journal.journal_jev
        i["particulars"] = e.entry_control_particulars if e.entry_control_particulars else e.entry_journal.journal_particulars
        if e.entry_control.account == e.entry_account:
            i["debit"] += e.entry_amount_debit
            i["credit"] += e.entry_amount_credit
            t_debit += e.entry_amount_debit
            t_credit += e.entry_amount_credit
            if e.entry_account.account_balance == "debit":
                balance += e.entry_amount_debit - e.entry_amount_credit
            elif e.entry_account.account_balance == "credit":
                balance += e.entry_amount_credit - e.entry_amount_debit
                
        if e.entry_account.account_type == "adjunct" and e.entry_account.account_parent == e.entry_control.account:
            if e.entry_account.account_balance == "debit":
                i["adjustment"] += e.entry_amount_credit - e.entry_amount_debit
                t_adjustment += e.entry_amount_credit - e.entry_amount_debit
                balance += e.entry_amount_debit - e.entry_amount_credit
            elif e.entry_account.account_balance == "credit":
                i["adjustment"] += e.entry_amount_debit - e.entry_amount_credit
                t_adjustment += e.entry_amount_debit - e.entry_amount_credit
                balance += e.entry_amount_credit - e.entry_amount_debit
        if e.entry_account.account_type == "contra" and e.entry_account.account_parent == e.entry_control.account:
            if e.entry_account.account_balance == "debit":
                i["adjustment"] += e.entry_amount_debit - e.entry_amount_credit
                t_adjustment += e.entry_amount_debit - e.entry_amount_credit
                balance += e.entry_amount_credit - e.entry_amount_debit
            elif e.entry_account.account_balance == "credit":
                i["adjustment"] += e.entry_amount_credit - e.entry_amount_debit
                t_adjustment += e.entry_amount_credit - e.entry_amount_debit
                balance += e.entry_amount_debit - e.entry_amount_credit
        if e.entry_account.account_type == "contra_imp" and e.entry_account.account_parent == e.entry_control.account:
            if e.entry_account.account_balance == "debit":
                i["impairment"] += e.entry_amount_debit - e.entry_amount_credit
                t_impairment += e.entry_amount_debit - e.entry_amount_credit
                balance += e.entry_amount_credit - e.entry_amount_debit
            elif e.entry_account.account_balance == "credit":
                i["impairment"] += e.entry_amount_credit - e.entry_amount_debit
                t_impairment += e.entry_amount_credit - e.entry_amount_debit
                balance += e.entry_amount_debit - e.entry_amount_credit
        if e.entry_account.account_type == "contra_dep" and e.entry_account.account_parent == e.entry_control.account:
            if e.entry_account.account_balance == "debit":
                i["adjustment"] += e.entry_amount_debit - e.entry_amount_credit
                t_adjustment += e.entry_amount_debit - e.entry_amount_credit
                balance += e.entry_amount_credit - e.entry_amount_debit
            elif e.entry_account.account_balance == "credit":
                i["adjustment"] += e.entry_amount_credit - e.entry_amount_debit
                t_adjustment += e.entry_amount_credit - e.entry_amount_debit
                balance += e.entry_amount_debit - e.entry_amount_credit
        if e.entry_account.account_type == "contra_ada" and e.entry_account.account_parent == e.entry_control.account:
            if e.entry_account.account_balance == "debit":
                i["doubtful"] += e.entry_amount_debit - e.entry_amount_credit
                t_doubtful += e.entry_amount_debit - e.entry_amount_credit
                balance += e.entry_amount_credit - e.entry_amount_debit
            elif e.entry_account.account_balance == "credit":
                i["doubtful"] += e.entry_amount_credit - e.entry_amount_debit
                t_doubtful += e.entry_amount_credit - e.entry_amount_debit
                balance += e.entry_amount_debit - e.entry_amount_credit

        i["balance"] += balance
    
        item_rows.append(i)
        ins = 1
    if ins == 0:
        i = {"token":"no_transaction","account":"","journal":"","fund":"","special":"","date":"","jev":"No Transaction","particulars":"","debit":0,"credit":0,"impairment":0,"doubtful":0,"adjustment":0,"balance":balance}
        item_rows.append(i)

    total_i = {"token":"total","account":"","journal":"","fund":"","special":"","date":"","jev":"Total","particulars":"","debit":t_debit,"credit":t_credit,"impairment":t_impairment,"doubtful":t_doubtful,"adjustment":t_adjustment,"balance":balance}
    item_rows.append(total_i)
    for row in item_rows:
        if row["token"] == "beginning":
            row["debit"] = 0
            row["credit"] = 0
            row["impairment"] = 0
            row["doubtful"] = 0
            row["adjustment"] = 0
            row["balance"] = beginning
            break

    return item_rows

def get_entries_v2(request,entity,other,other_item,last_period,period_start,period_end,fund_js,special_js,unapproved_js,ignore_period_start=False):
    item_rows = []
    entries = other_item.entries.filter(Q(entry_account__account_type=other) | Q(entry_account__account_parent__account_type=other))
    entries = get_entries2(request,entity,entries,fund_js,special_js,unapproved_js)
    ignore_period_start = True if ignore_period_start in ["true",True] else False
    
    beginning = 0
    beginning_qua = 0
    beginning_cost = 0
    beginning_adjustment = 0
    beginning_impairment = 0
    beginning_depreciation = 0
    balance = 0
    t_qua = 0
    t_cost = 0
    t_adjustment = 0
    t_impairment = 0
    t_depreciation = 0
    ins = 0
    if not ignore_period_start:
        beginning_i = {"token":"beginning","account":"","journal":"","fund":"","special":"","date":"","jev":"Beginning Balance","particulars":"","quantity":0,"unit":0,"total":0,"accumulated":0,"adjustment":0,"balance":0}
        item_rows.append(beginning_i)
    for e in entries:
        j = e.entry_journal
        i = {"token":"","account":"","journal":"","fund":"","special":"","date":"","jev":"","particulars":"","quantity":0,"unit":0,"total":0,"accumulated":0,"adjustment":0,"balance":0}
        if not j:
            continue
        info = JournalInfo(entity).get_info(j)
        if not ignore_period_start:
            if info["date"] < period_start or info["type"] == "beginning":
                if e.entry_control.account == e.entry_account:
                    bal = e.entry_amount_debit - e.entry_amount_credit
                    try:
                        qua = abs(int(e.entry_control_quantity))
                    except Exception:
                        qua = 0
                    if e.entry_control_type == "recognition":
                        beginning_cost += bal
                        if bal >= 0:
                            beginning_qua += qua
                        else:
                            beginning_qua -= qua
                    elif e.entry_control_type == "derecognition":
                        beginning_adjustment += bal
                        if bal >= 0:
                            beginning_qua -= qua
                        else:
                            beginning_qua += qua
                    else:
                        beginning_adjustment += bal
                        
                if e.entry_account.account_type == "adjunct" and e.entry_account.account_parent == e.entry_control.account:
                    beginning_adjustment += e.entry_amount_debit - e.entry_amount_credit
                if e.entry_account.account_type == "contra" and e.entry_account.account_parent == e.entry_control.account:
                    beginning_adjustment += e.entry_amount_credit - e.entry_amount_debit
                if e.entry_account.account_type == "contra_imp" and e.entry_account.account_parent == e.entry_control.account:
                    beginning_impairment += e.entry_amount_credit - e.entry_amount_debit
                if e.entry_account.account_type == "contra_dep" and e.entry_account.account_parent == e.entry_control.account:
                    beginning_depreciation += e.entry_amount_credit - e.entry_amount_debit
                if e.entry_account.account_type == "contra_ada" and e.entry_account.account_parent == e.entry_control.account:
                    beginning_adjustment += e.entry_amount_credit - e.entry_amount_debit
                beginning += + e.entry_amount_debit - e.entry_amount_credit
                balance = beginning
                t_qua = beginning_qua
                t_cost = beginning_cost
                t_adjustment = beginning_adjustment
                t_impairment = beginning_impairment
                t_depreciation = beginning_depreciation
                continue
        if info["date"] > period_end:
            continue
        i["token"] = str(e.token)
        i["account"] = str(e.entry_account_id)
        i["journal"] = str(e.entry_journal_id)
        i["fund"] = e.entry_journal.journal_fund
        i["special"] = e.entry_special
        i["date"] = e.entry_journal.journal_date
        i["jev"] = e.entry_journal.journal_jev
        i["particulars"] = e.entry_control_particulars if e.entry_control_particulars else e.entry_journal.journal_particulars
        if e.entry_control.account == e.entry_account:
            bal = e.entry_amount_debit - e.entry_amount_credit
            try:
                qua = abs(int(e.entry_control_quantity))
            except Exception:
                qua = 0
            if e.entry_control_type == "recognition":
                if isinstance(bal, (int, float, Decimal)) and isinstance(qua, (int, float, Decimal)) and qua != 0:
                    i["unit"] = bal / qua
                else:
                    i["unit"] = 0
                i["total"] += bal
                i["quantity"] = qua
                t_cost += bal
                if bal >= 0:
                    t_qua += qua
                else:
                    t_qua -= qua
            elif e.entry_control_type == "derecognition":
                i["adjustment"] += bal
                i["quantity"] = qua
                t_adjustment += bal
                if bal >= 0:
                    t_qua += qua
                else:
                    t_qua -= qua
            else:
                i["quantity"] = 0
                i["unit"] = 0
                i["adjustment"] += bal
                t_adjustment += bal
        if e.entry_account.account_type == "adjunct" and e.entry_account.account_parent == e.entry_control.account:
            i["adjustment"] += e.entry_amount_debit - e.entry_amount_credit
            t_adjustment += e.entry_amount_debit - e.entry_amount_credit
        if e.entry_account.account_type == "contra" and e.entry_account.account_parent == e.entry_control.account:
            i["adjustment"] += e.entry_amount_debit - e.entry_amount_credit
            t_adjustment += e.entry_amount_debit - e.entry_amount_credit
        if e.entry_account.account_type == "contra_imp" and e.entry_account.account_parent == e.entry_control.account:
            i["accumulated"] += e.entry_amount_credit - e.entry_amount_debit
            t_impairment += e.entry_amount_credit - e.entry_amount_debit
        if e.entry_account.account_type == "contra_dep" and e.entry_account.account_parent == e.entry_control.account:
            i["accumulated"] += e.entry_amount_credit - e.entry_amount_debit
            t_depreciation += e.entry_amount_credit - e.entry_amount_debit
        if e.entry_account.account_type == "contra_ada" and e.entry_account.account_parent == e.entry_control.account:
            i["adjustment"] += e.entry_amount_debit - e.entry_amount_credit
            t_adjustment += e.entry_amount_debit - e.entry_amount_credit
        balance += e.entry_amount_debit - e.entry_amount_credit
        i["balance"] += balance

        item_rows.append(i)
        ins = 1
    if ins == 0:
        i = {"token":"no_transaction","journal":"","fund":"","special":"","date":"","jev":"No Transaction","particulars":"","quantity":0,"unit":0,"total":0,"accumulated":0,"adjustment":0,"balance":balance}
        item_rows.append(i)
    t_accumulated = t_impairment + t_depreciation
    total_i = {"token":"total","journal":"","fund":"","special":"","date":"","jev":"Total","particulars":"","quantity":t_qua,"unit":0,"total":t_cost,"accumulated":t_accumulated,"adjustment":t_adjustment,"balance":balance}
    item_rows.append(total_i)
    for row in item_rows:
        if row["token"] == "beginning":
            beginning_accumulated = beginning_impairment + beginning_depreciation
            row["quantity"] = beginning_qua
            row["total"] = beginning_cost
            row["accumulated"] = beginning_accumulated
            row["adjustment"] = beginning_adjustment
            row["balance"] = beginning
            break
    return item_rows

def get_entries_v3(request,entity,other,other_item,last_period,period_start,period_end,fund_js,special_js,unapproved_js,ignore_period_start=False):
    item_rows = []
    entries = other_item.entries.filter(Q(entry_account__account_type=other) | Q(entry_account__account_parent__account_type=other))
    entries = get_entries2(request,entity,entries,fund_js,special_js,unapproved_js)
    ignore_period_start = True if ignore_period_start in ["true",True] else False

    beginning_t_bq = 0
    beginning_t_bu = 0
    beginning_t_bt = 0
    t_bq = 0
    t_bt = 0
    
    ins = 0
    
    main = MainInfo(entity).get_info()
    inv_method = main["inventory_system"]
    if inv_method in ["perpetual","periodic"]:
        method = inv_method
    else:
        method = "perpetual"


    if not ignore_period_start:
        beginning_i = {"token":"beginning","account":"","journal":"","fund":"","special":"","date":"","jev":"Beginning Balance",
                    "r_quantity":0,"r_unit":0,"r_total":0,
                    "i_quantity":0,"i_unit":0,"i_total":0,
                    "b_quantity":0,"b_unit":0,"b_total":0}
        item_rows.append(beginning_i)

    if method == "perpetual":
        for e in entries:
            j = e.entry_journal
            i = {"token":"","account":"","journal":"","fund":"","special":"","date":"","jev":"",
                    "r_quantity":0,"r_unit":0,"r_total":0,
                    "i_quantity":0,"i_unit":0,"i_total":0,
                    "b_quantity":0,"b_unit":0,"b_total":0}
            if not j:
                continue
            info = JournalInfo(entity).get_info(j)
            if not ignore_period_start:
                if info["date"] < period_start or info["type"] == "beginning":
                    debit = e.entry_amount_debit
                    credit = e.entry_amount_credit
                    if e.entry_control.account == e.entry_account:

                        try:
                            qua = abs(int(e.entry_control_quantity))
                        except Exception:
                            qua = 0
                            
                        if debit > 0:
                            beginning_t_bq += qua
                            beginning_t_bt += debit

                        if credit > 0:
                            beginning_t_bq -= qua
                            beginning_t_bt -= credit

                        if beginning_t_bq:
                            beginning_t_bu = beginning_t_bt / beginning_t_bq
                        else:
                            beginning_t_bu = 0
                    
                    
                    if e.entry_account.account_type == "adjunct" and e.entry_account.account_parent == e.entry_control.account:
                        if debit > 0:
                            beginning_t_bt += debit

                        if credit > 0:
                            beginning_t_bt -= credit

                    if e.entry_account.account_type in ["contra","contra_imp","contra_dep","contra_ada"] and e.entry_account.account_parent == e.entry_control.account:
                        if debit > 0:
                            beginning_t_bt += debit

                        if credit > 0:
                            beginning_t_bt -= credit

                    t_bq = beginning_t_bq
                    t_bt = beginning_t_bt
                    continue
                if info["date"] > period_end:
                    continue
            i["token"] = str(e.token)
            i["account"] = str(e.entry_account_id)
            i["journal"] = str(e.entry_journal_id)
            i["fund"] = e.entry_journal.journal_fund
            i["special"] = e.entry_special
            i["date"] = e.entry_journal.journal_date
            i["jev"] = e.entry_journal.journal_jev
            
            debit = e.entry_amount_debit
            credit = e.entry_amount_credit

            if e.entry_control.account == e.entry_account:
                try:
                    qua = abs(int(e.entry_control_quantity))
                except Exception:
                    qua = 0

                if debit > 0:
                    i["r_unit"] += debit / qua if qua else 0
                    i["r_total"] += debit
                    i["r_quantity"] += qua

                    t_bq += qua
                    t_bt += debit

                if credit > 0:
                    i["i_unit"] += credit / qua if qua else 0
                    i["i_total"] += credit
                    i["i_quantity"] += qua

                    t_bq -= qua
                    t_bt -= credit

                i["b_quantity"] += t_bq
                i["b_total"] += t_bt

                if i["b_quantity"]:
                    i["b_unit"] += i["b_total"] / i["b_quantity"]

            if e.entry_account.account_type == "adjunct" and e.entry_account.account_parent == e.entry_control.account:
                if debit > 0:
                    t_bt += debit
                if credit > 0:
                    t_bt -= credit

                i["b_total"] += t_bt
            if e.entry_account.account_type in ["contra","contra_imp","contra_dep","contra_ada"] and e.entry_account.account_parent == e.entry_control.account:
                if debit > 0:
                    t_bt += debit
                if credit > 0:
                    t_bt -= credit

                i["b_total"] += t_bt

            item_rows.append(i)
            ins = 1
        

    elif method == "periodic":
        pass

    if ins == 0:
        u = 0
        if t_bq:
            u = t_bt / t_bq
        
        i = {"token":"no_transaction","account":"","journal":"","fund":"","special":"","date":"","jev":"No Transaction",
                    "r_quantity":0,"r_unit":0,"r_total":0,
                    "i_quantity":0,"i_unit":0,"i_total":0,
                    "b_quantity":t_bq,"b_unit":u,"b_total":t_bt}
        item_rows.append(i)
    for row in item_rows:
        if row["token"] == "beginning":
            row["b_quantity"] = beginning_t_bq
            row["b_unit"] = beginning_t_bu
            row["b_total"] = beginning_t_bt
            break

    return item_rows

def get_entries_v4(request,entity,other,other_item,last_period,period_start,period_end,fund_js,special_js,unapproved_js,ignore_period_start=False):
    item_rows = []
    entries = get_entries2(request,entity,entity.entries,fund_js,special_js,unapproved_js)
    entries = entries.filter(entry_tax=other,entry_tax_name=other_item)
    ignore_period_start = True if ignore_period_start in ["true",True] else False

    beginning = 0
    beginning_debit = 0
    beginning_credit = 0
    balance = 0
    t_debit = 0
    t_credit = 0
    ins = 0
    if not ignore_period_start:
        beginning_i = {"token":"beginning","account":"","journal":"","fund":"","special":"","date":"","jev":"Beginning Balance","particulars":"","debit":0,"credit":0,"balance":0}
        item_rows.append(beginning_i)
    for e in entries:
        j = e.entry_journal
        i = {"token":"","account":"","journal":"","fund":"","special":"","date":"","jev":"","particulars":"","debit":0,"credit":0,"balance":0}
        if not j:
            continue
        info = JournalInfo(entity).get_info(j)
        if not ignore_period_start:
            if info["date"] < period_start or info["type"] == "beginning":
                if e.entry_account.account_balance == "debit":
                    beginning += e.entry_amount_debit - e.entry_amount_credit
                elif e.entry_account.account_balance == "credit":
                    beginning += e.entry_amount_credit - e.entry_amount_debit          

                balance = beginning
                t_debit = beginning_debit
                t_credit = beginning_credit
                continue
        if info["date"] > period_end:
            continue
        i["token"] = str(e.token)
        i["account"] = str(e.entry_account_id)
        i["journal"] = str(e.entry_journal_id)
        i["fund"] = e.entry_journal.journal_fund
        i["special"] = e.entry_special
        i["date"] = e.entry_journal.journal_date
        i["jev"] = e.entry_journal.journal_jev
        i["particulars"] = e.entry_control_particulars if e.entry_control_particulars else e.entry_journal.journal_particulars
        i["debit"] += e.entry_amount_debit
        i["credit"] += e.entry_amount_credit
        t_debit += e.entry_amount_debit
        t_credit += e.entry_amount_credit
        if e.entry_account.account_balance == "debit":
            balance += e.entry_amount_debit - e.entry_amount_credit
        elif e.entry_account.account_balance == "credit":
            balance += e.entry_amount_credit - e.entry_amount_debit

        i["balance"] += balance
    
        item_rows.append(i)
        ins = 1
    if ins == 0:
        i = {"token":"no_transaction","account":"","journal":"","fund":"","special":"","date":"","jev":"No Transaction","particulars":"","debit":0,"credit":0,"balance":balance}
        item_rows.append(i)

    total_i = {"token":"total","account":"","journal":"","fund":"","special":"","date":"","jev":"Total","particulars":"","debit":t_debit,"credit":t_credit,"balance":balance}
    item_rows.append(total_i)
    for row in item_rows:
        if row["token"] == "beginning":
            row["debit"] = beginning_debit
            row["credit"] = beginning_credit
            row["balance"] = beginning
            break

    return item_rows

def get_entries_v5(request,entity,accountable_js):
    accountable = readToken(request,accountable_js)
    if accountable == "No Accountability":
        fields = entity.fields.filter(Q(accountable__isnull=True) | Q(accountable="")).order_by("account__account_code","account__account_name",Case(When(status="disabled", then=Value(1)),default=Value(0),output_field=IntegerField(),),"name",)
    else:
        fields = entity.fields.filter(accountable=accountable).order_by("account__account_code","account__account_name",Case(When(status="disabled", then=Value(1)),default=Value(0),output_field=IntegerField(),),"name",)
    subsidiary = fields.filter(account__account_type="subsidiary")
    inventory = fields.filter(account__account_type="inventory")
    property = fields.filter(account__account_type="property")
    property_inv = fields.filter(account__account_type="property_inv")
    intangible = fields.filter(account__account_type="intangible")
    bio = fields.filter(account__account_type="bio")
    progress = fields.filter(account__account_type="progress")
    others = fields.filter(account__account_type="others")

    item_rows = []
    def getAccountable(field,other):
        if other == "subsidiary":
            label = "Other Accountabilities"
        elif other == "inventory":
            label = "Inventory"
        elif other == "property":
            label = "Property, Plant, and Equipment"
        elif other == "property_inv":
            label = "Investment Property"
        elif other == "intangible":
            label = "Intangible Assets"
        elif other == "bio":
            label = "Biological Assets"
        elif other == "progress":
            label = "Construction in Progress"
        elif other == "others":
            label = "Other Property Assets"

        accounted={
            "label":label,
            "items":[]
        }

        items = []
        for f in field:
            amount = 0
            quantity = 0
            i = {"token": str(f.token), "account_code": f.account.account_code, "account_name": f.account.account_name, "name": f.name, "code": f.code, "description": f.description, "quantity": "", "amount": "",}
            entries = f.entries.filter(Q(entry_account__account_type=other) | Q(entry_account__account_parent__account_type=other))
            entries = get_entries2(request,entity,entries,None,None,True)
            for e in entries:
                j = e.entry_journal
                if not j:
                    continue
                if e.entry_control.account == e.entry_account:
                    if e.entry_account.account_balance == "debit":
                        amount += e.entry_amount_debit - e.entry_amount_credit
                    elif e.entry_account.account_balance == "credit":
                        amount += e.entry_amount_credit - e.entry_amount_debit
                    if other == "subsidiary":
                        continue
                    try:
                        qua = abs(int(e.entry_control_quantity))
                    except Exception:
                        qua = 0
                    if e.entry_control_type == "recognition":
                        if amount >= 0:
                            quantity += qua
                        else:
                            quantity -= qua
                    elif e.entry_control_type == "derecognition":
                        if amount >= 0:
                            quantity -= qua
                        else:
                            quantity += qua
            i["amount"] = amount
            if other == "subsidiary":
                i["quantity"] = ""
            else:
                i["quantity"] = quantity
            items.append(i)
        accounted["items"] = items
        return accounted

    item_rows.append(getAccountable(inventory,"inventory"))
    item_rows.append(getAccountable(property,"property"))
    item_rows.append(getAccountable(property_inv,"property_inv"))
    item_rows.append(getAccountable(intangible,"intangible"))
    item_rows.append(getAccountable(bio,"bio"))
    item_rows.append(getAccountable(progress,"progress"))
    item_rows.append(getAccountable(others,"others"))
    item_rows.append(getAccountable(subsidiary,"subsidiary"))

    return item_rows, accountable


def get_entries2(request,entity,entries,fund_js,special_js,unapproved_js):

    if fund_js:
        fund = fetchObject(fund_js,entity.funds)
        if fund:
            entries = entries.filter(entry_journal__journal_fund=fund)
    if special_js:
        special = fetchObject(special_js,entity.specials)
        if special:
            entries = entries.filter(entry_special=special)

    if not unapproved_js in ["true",True]:
        entries = entries.filter(entry_journal__journal_approved_status="approved")

    entries = entries.order_by("entry_journal__journal_date","entry_journal__journal_jev")
    return entries

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_multi(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    message = []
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
                        account_code = safeGet(row,0).strip()
                        account = entity.accounts.filter(account_code=account_code).first()
                        if not account:
                            raise Exception("Missing Account")
                        other = account.account_type
                        if other not in ["subsidiary","inventory","property_inv","property","bio","intangible","others","progress"]:
                            raise Exception("Invalid Account")
                        
                        sub_code = safeGet(row,1).strip()
                        sub_account = entity.sub_accounts.filter(sub_account=account,sub_code=sub_code).first()

                        office_code = safeGet(row,2).strip()
                        office = entity.offices.filter(office_code=office_code).first()

                        date = safeGet(row, 3).strip() or None
                        code = safeGet(row, 4).strip() or ""
                        name = safeGet(row, 5).strip() or ""
                        accountable = safeGet(row, 6).strip() or ""
                        description = safeGet(row, 7).strip() or ""
                        info_address = safeGet(row, 8).strip() or ""
                        info_contact = safeGet(row, 9).strip() or ""
                        info_office = safeGet(row, 10).strip() or ""
                        info_business = safeGet(row, 11).strip() or ""
                        info_tin = safeGet(row, 12).strip() or ""
                        number = safeGet(row, 13).strip() or ""
                        remarks = safeGet(row, 14).strip() or ""
                        counts = safeGet(row, 15).strip() or ""
                        location = safeGet(row, 16).strip() or ""

                        property_land_lot = safeGet(row, 17).strip() or ""
                        property_land_title = safeGet(row, 18).strip() or ""
                        property_land_area = safeGet(row, 19).strip() or ""
                        property_land_classification = safeGet(row, 20).strip() or ""
                        property_land_td = safeGet(row, 21).strip() or ""
                        property_bldg_made = safeGet(row, 22).strip() or ""
                        property_bldg_floor = safeGet(row, 23).strip() or ""
                        property_bldg_area = safeGet(row, 24).strip() or ""
                        property_road_made = safeGet(row, 25).strip() or ""
                        property_road_length = safeGet(row, 26).strip() or ""
                        property_road_width = safeGet(row, 27).strip() or ""
                        property_road_thickness = safeGet(row, 28).strip() or ""

                        method = safeGet(row, 29).strip() or "none"
                        frequency = safeGet(row, 30).strip() or ""
                        date_started = safeGet(row, 31).strip() or None
                        date_ended = safeGet(row, 32).strip() or None                                               
                        monthly = decimalGet(safeGet(row,33))
                        rate = decimalGet(safeGet(row,34))
                        life = safeGet(row, 35).strip() or 0
                        salvage = decimalGet(safeGet(row,36))

                        account,number,code,date,name,accountable,life,method,frequency,rate,date_started,date_ended,location,counts,message,p_checked_1,p_checked_2 = other_save_validation(request,entity,other,account,number,code,date,name,accountable,life,method,frequency,rate,date_started,date_ended,location,counts)
                        if message:
                            raise Exception(message)
                        
                        if p_checked_1 is not True:
                            raise Exception("No permission to import fields")
                        
                        other_item = entity.fields.create(
                            account = account,
                            sub_account = sub_account,
                            office = office,
                            
                            code = code,
                            name = name,
                            number = number,
                            accountable = accountable,
                            description = description,
                            date = date,
                            remarks = remarks,
                            counts = counts,

                            method = method,
                            date_started = date_started,
                            date_ended = date_ended,
                            frequency = frequency,
                            life = life,
                            salvage = salvage,
                            location = location,

                            rate = rate,
                            monthly = monthly,

                            info_address = info_address,
                            info_contact = info_contact,
                            info_office = info_office,
                            info_business = info_business,
                            info_tin = info_tin,

                            property_land_lot = property_land_lot,
                            property_land_title = property_land_title,
                            property_land_area = property_land_area,
                            property_land_classification = property_land_classification,
                            property_land_td = property_land_td,

                            property_bldg_made = property_bldg_made,
                            property_bldg_floor = property_bldg_floor,
                            property_bldg_area = property_bldg_area,
                            property_road_made = property_road_made,

                            property_road_length = property_road_length,
                            property_road_width = property_road_width,
                            property_road_thickness = property_road_thickness,
                            
                            creator = request.user.profile,
                            entity_id = request.entity.token
                        )
                        create_log(request,entity,other,"add","",other_item)

                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": "Succeeded in importing but may not include invalid fields","error":errors})
            else:
                return JsonResponse({"status": "success", "message": "Succeeded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": "Failed to import fields","error":str(e)})
    return JsonResponse({"status": "error", "message": "Failed to import fields"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_get(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    if request.method == "POST":
        form = item_add(request.POST)
        if not form.is_valid():
            error_messages = [
                f"{form.fields[fields].label}: {err}"
                for fields, errors in form.errors.items()
                for err in errors
            ]
            return JsonResponse({"status": "error","message":error_messages})

        data = form.cleaned_data
        result,other_item,message = other_save_helper(request,entity,data,other)
        if result == "success":
            modal = f"Update {other_item.name}"
            mode = "view"
            if other_item:
                other_token = other_item.token
                account_token = other_item.account_id
                account = other_item.account
                if other_item.life not in [None, ""]:
                    other_item.life = int(other_item.life)
        else:
            return JsonResponse({"status": result, "message": "Failed to save item","error": message})
    else:   
        other_token = request.GET.get("token")
        other_item = fetchObject(other_token,entity.fields)
        account_token = request.GET.get("accounts")
        account = fetchObject(account_token,entity.accounts)
        if account:
            if not account.account_type in ["subsidiary","inventory","property_inv","property","bio","intangible","others","progress"]:
                account = None
            if other == "any":
                other = account.account_type
            if not account.account_type == other:
                return JsonResponse({"status": result, "message": "Select Account","error": message})
        if other_item:
            modal = f"Update {other_item.name}"
            mode = request.GET.get("mode")
            if other_item and other_item.life not in [None, ""]:
                other_item.life = int(other_item.life)
        else:
            modal = "Add"
            mode = "add"
    if not account:
        return JsonResponse({"status": result, "message": "Select Account","error": message})
    accounts = getListAccounts(request,entity).filter(account_type=other,pk=account.pk)
    offices = getListOffices(request,entity)
    sub_accounts = account.sub_accounts.all()
    names = getListNames(request,entity)
    context = {
        "modal_title": modal,
        "mode": mode,
        "account": account,
        "accounts": accounts,
        "sub_accounts": sub_accounts,
        "offices": offices,
        'methods': AMORTIZATION_METHOD,
        'frequencies': AMORTIZATION_FREQUENCY,
        "name": names,
        "life": range(0, 101),
        "other_item": other_item,
        "token": other_token,
        "other": other,
    }
    html_modal = render_to_string("other_panel_new_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message,"reload":"other"})
    
def other_save_helper(request,entity,data,other):
    try:
        with transaction.atomic():
            account = fetchObject(request.POST.get("account"),entity.accounts)
            sub_account = fetchObject(request.POST.get("sub_account"),entity.sub_accounts)
            office = fetchObject(request.POST.get("office"),entity.offices)

            number = data.get("number") or ""
            code = data.get("code") or ""
            name = request.POST.get("name") or ""
            accountable = request.POST.get("accountable") or ""
            description = data.get("description") or ""
            date = data.get("date") or None
            info_address = data.get("info_address") or ""
            info_contact = data.get("info_contact") or ""
            info_office = data.get("info_office") or ""
            info_business = data.get("info_business") or ""
            info_tin = data.get("info_tin") or ""
            remarks = data.get("remarks") or ""
            counts = data.get("counts") or ""
            location = data.get("location") or ""

            method = data.get("method") or "none"
            date_started = data.get("date_started") or None
            date_ended = data.get("date_ended") or None
            frequency = data.get("frequency") or ""
            life = data.get("life") or 0
            
            salvage = decimalGet(data.get("salvage"))
            rate = decimalGet(data.get("rate"))
            monthly = decimalGet(data.get("monthly"))

            property_land_lot = data.get("property_land_lot") or ""
            property_land_title = data.get("property_land_title") or ""
            property_land_area = data.get("property_land_area") or ""
            property_land_classification = data.get("property_land_classification") or ""
            property_land_td = data.get("property_land_td") or ""

            property_bldg_made = data.get("property_bldg_made") or ""
            property_bldg_floor = data.get("property_bldg_floor") or ""
            property_bldg_area = data.get("property_bldg_area") or ""
            
            property_road_made = data.get("property_road_made") or ""
            property_road_length = data.get("property_road_length") or ""
            property_road_width = data.get("property_road_width") or ""
            property_road_thickness = data.get("property_road_thickness") or ""

            account,number,code,date,name,accountable,life,method,frequency,rate,date_started,date_ended,location,counts,message,p_checked_1,p_checked_2 = other_save_validation(request,entity,other,account,number,code,date,name,accountable,life,method,frequency,rate,date_started,date_ended,location,counts)
            if message:
                raise Exception(message)
            other_token = request.POST.get("token")
            other_item = fetchObject(other_token,entity.fields)
            if other_item:
                if p_checked_1 is not True:
                    return p_checked_1
                log = create_log(request,entity,other,"update","",other_item)
                other_item.account = account
                other_item.sub_account = sub_account
                other_item.office = office
                other_item.number = number
                other_item.code = code
                other_item.name = name
                other_item.accountable = accountable
                other_item.description = description
                other_item.info_address = info_address
                other_item.info_contact = info_contact
                other_item.info_office = info_office
                other_item.info_business = info_business
                other_item.info_tin = info_tin
                other_item.date = date
                other_item.remarks = remarks
                other_item.counts = counts
                other_item.method = method
                other_item.date_started = date_started
                other_item.date_ended = date_ended
                other_item.frequency = frequency
                other_item.life = life
                other_item.salvage = salvage
                other_item.location = location
                other_item.rate = rate
                other_item.monthly = monthly
                other_item.property_land_lot = property_land_lot
                other_item.property_land_title = property_land_title
                other_item.property_land_area = property_land_area
                other_item.property_land_classification = property_land_classification
                other_item.property_land_td = property_land_td
                other_item.property_bldg_made = property_bldg_made
                other_item.property_bldg_floor = property_bldg_floor
                other_item.property_bldg_area = property_bldg_area
                other_item.property_road_made = property_road_made
                other_item.property_road_length = property_road_length
                other_item.property_road_width = property_road_width
                other_item.property_road_thickness = property_road_thickness
                other_item.save()
                create_log(request,entity,other,"update","",other_item,log)
            else:
                if p_checked_2 is not True:
                    return p_checked_2
                other_item = entity.fields.create(
                    account = account,
                    sub_account = sub_account,
                    office = office,
                    
                    code = code,
                    name = name,
                    accountable = accountable,
                    number = number,
                    description = description,
                    date = date,
                    remarks = remarks,
                    counts = counts,

                    method = method,
                    date_started = date_started,
                    date_ended = date_ended,
                    frequency = frequency,
                    life = life,
                    salvage = salvage,
                    location = location,

                    rate = rate,
                    monthly = monthly,

                    info_address = info_address,
                    info_contact = info_contact,
                    info_office = info_office,
                    info_business = info_business,
                    info_tin = info_tin,

                    property_land_lot = property_land_lot,
                    property_land_title = property_land_title,
                    property_land_area = property_land_area,
                    property_land_classification = property_land_classification,
                    property_land_td = property_land_td,

                    property_bldg_made = property_bldg_made,
                    property_bldg_floor = property_bldg_floor,
                    property_bldg_area = property_bldg_area,
                    property_road_made = property_road_made,

                    property_road_length = property_road_length,
                    property_road_width = property_road_width,
                    property_road_thickness = property_road_thickness,

                    creator = request.user.profile,
                    entity_id = request.entity.token
                )
                create_log(request,entity,other,"add","",other_item)
            
            return "success", other_item, "Item has been saved"
    except Exception as e:
        return "error", None, str(e)

def other_save_validation(request,entity,other,account,number,code,date,name,accountable,life,method,frequency,rate,date_started,date_ended,location,counts):
    message = []
    if not account:
        message.append("Missing account")

    if not code:
        message.append("Missing code")
            
    if not method in [item["type"] for item in AMORTIZATION_METHOD]:
        if other in ["inventory","subsidiary"]:
            method = "none"
        else:
            message.append("Missing method")

    if not method == "none":
        if other == "subsidiary" or other == "intangible":
            if not frequency or not frequency in [item["type"] for item in AMORTIZATION_FREQUENCY]:
                message.append("Missing frequency")
        else:
            frequency = None
        
            if not date:
                message.append("Missing date")

    
    p_checked_1 = True
    p_checked_2 = True
    if accountable == "No Accountability":
        message.append("Accountability name not allowed")

    if other == "subsidiary":
        p_checked_1 = permCheck(request, "subsidiary_add", mode="json")
        p_checked_2 = permCheck(request, "subsidiary_edit", mode="json")
        life = 0
        if not name:
            message.append("Missing name")
        if not method == "none":
            if not rate:
                message.append("Missing rate")
            if not date_started:
                message.append("Missing start amort/dep date")
            if not date_ended:
                message.append("Missing maturity date")
    elif other == "inventory":
        p_checked_1 = permCheck(request, "inventory_add", mode="json")
        p_checked_2 = permCheck(request, "inventory_edit", mode="json")
        life = 0
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not date_started:
                message.append("Missing start amort/dep date")
    elif other == "property_inv":
        p_checked_1 = permCheck(request, "property_inv_add", mode="json")
        p_checked_2 = permCheck(request, "property_inv_edit", mode="json")
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not date_started:
                message.append("Missing start amort/dep date")
            if not life:
                message.append("Missing life")
    elif other == "property":
        p_checked_1 = permCheck(request, "property_add", mode="json")
        p_checked_2 = permCheck(request, "property_edit", mode="json")
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not date_started:
                message.append("Missing start amort/dep date")
            if not life:
                message.append("Missing life")
    elif other == "intangible":
        p_checked_1 = permCheck(request, "intangible_add", mode="json")
        p_checked_2 = permCheck(request, "intangible_edit", mode="json")
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not rate:
                message.append("Missing rate")
            if not date_started:
                message.append("Missing start amort/dep date")
    elif other == "bio":
        p_checked_1 = permCheck(request, "bio_add", mode="json")
        p_checked_2 = permCheck(request, "bio_edit", mode="json")
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not date_started:
                message.append("Missing start amort/dep date")
            if not life:
                message.append("Missing life")
    elif other == "progress":
        p_checked_1 = permCheck(request, "progress_add", mode="json")
        p_checked_2 = permCheck(request, "progress_edit", mode="json")
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not date_started:
                message.append("Missing start amort/dep date")
            if not life:
                message.append("Missing life")
    elif other == "others":
        p_checked_1 = permCheck(request, "others_add", mode="json")
        p_checked_2 = permCheck(request, "others_edit", mode="json")
        if not name:
            message.append("Missing name")
        if not accountable:
            message.append("Missing accountable")
        if not method == "none":
            if not date_started:
                message.append("Missing start amort/dep date")
            if not life:
                message.append("Missing life")
    else:
        message.append("Failed to save item")

    return account,number,code,date,name,accountable,life,method,frequency,rate,date_started,date_ended,location,counts,message,p_checked_1,p_checked_2
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_enable(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':
        p_checked = True
        if other == "subsidiary":
            p_checked = permCheck(request, "subsidiary_edit", mode="json")
        elif other == "inventory":
            p_checked = permCheck(request, "inventory_edit", mode="json")
        elif other == "property_inv":
            p_checked = permCheck(request, "property_inv_edit", mode="json")
        elif other == "property":
            p_checked = permCheck(request, "property_edit", mode="json")
        elif other == "intangible":
            p_checked = permCheck(request, "intangible_edit", mode="json")
        elif other == "bio":
            p_checked = permCheck(request, "bio_edit", mode="json")
        elif other == "progress":
            p_checked = permCheck(request, "progress_edit", mode="json")
        elif other == "others":
            p_checked = permCheck(request, "others_edit", mode="json")

        if p_checked is not True:
            return p_checked 

        try:
            data = json.loads(request.body)
        except Exception:
            return JsonResponse({"status":"error","message": "Failed to update item"})
        selected = data.get("selected", [])
        if not selected:
            return JsonResponse({"status":"error","message": "Select item"})
        if selected:
            for s in selected:
                try:
                    with transaction.atomic():
                        control = s.get("control")
                        if control == "summary":
                            continue
                        other_item = fetchObject(control,entity.fields)
                        if not other_item:
                            continue
                        log = create_log(request,entity,other,"status","",other_item)
                        other_item.status = "enabled"
                        other_item.save()
                        create_log(request,entity,other,"status","",other_item,log)
                except Exception as e:
                    return JsonResponse({"status":"error","message": "Failed to update item", "error": str(e)})
        return JsonResponse({"status":"success","message": "Item has been enabled","reload":"ledger"})
    return JsonResponse({"status":"error","message": "Failed to update item"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_disable(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':
        p_checked = True
        if other == "subsidiary":
            p_checked = permCheck(request, "subsidiary_edit", mode="json")
        elif other == "inventory":
            p_checked = permCheck(request, "inventory_edit", mode="json")
        elif other == "property_inv":
            p_checked = permCheck(request, "property_inv_edit", mode="json")
        elif other == "property":
            p_checked = permCheck(request, "property_edit", mode="json")
        elif other == "intangible":
            p_checked = permCheck(request, "intangible_edit", mode="json")
        elif other == "bio":
            p_checked = permCheck(request, "bio_edit", mode="json")
        elif other == "progress":
            p_checked = permCheck(request, "progress_edit", mode="json")
        elif other == "others":
            p_checked = permCheck(request, "others_edit", mode="json")

        if p_checked is not True:
            return p_checked 

        try:
            data = json.loads(request.body)
        except Exception:
            return JsonResponse({"status":"error","message": "Failed to update item"})
        selected = data.get("selected", [])
        if not selected:
            return JsonResponse({"status":"error","message": "Select item"})
        if selected:
            for s in selected:
                try:
                    with transaction.atomic():
                        control = s.get("control")
                        if control == "summary":
                            continue
                        other_item = fetchObject(control,entity.fields)
                        if not other_item:
                            continue
                        log = create_log(request,entity,other,"status","",other_item)
                        other_item.status = "disabled"
                        other_item.save()
                        create_log(request,entity,other,"status","",other_item,log)
                except Exception as e:
                    return JsonResponse({"status":"error","message": "Failed to update item", "error":str(e)})
        return JsonResponse({"status":"success","message": "Item has been disabled","reload":"ledger"})
    return JsonResponse({"status":"error","message": "Failed to update item"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_amortize_get(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["accounts"])

    account_js = request.GET.get("accounts")
    account = fetchObject(account_js,accounts)
    if account: 
        modal_title = f"{account.account_code} {account.account_name}"
        accumulated = account.accounts_parent.filter(account_type="contra_dep")
        expenses = accounts.filter(account_class_sub="expense")

        context = {
            "accumulated":accumulated,
            "expenses":expenses,
            "other": other,
            "modal_title": modal_title,
            }
        html_modal = render_to_string("other_panel_amortization_modal.html",context,request)
        return JsonResponse({"html_modal":html_modal})
    return JsonResponse({"status":"error","message":"Cannot add depreciation entry"})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_amortize(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':
        try:
            p_checked = True
            if other == "subsidiary":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "inventory":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "property_inv":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "property":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "intangible":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "bio":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "progress":
                p_checked = permCheck(request, "journal_add_regular", mode="json")
            elif other == "others":
                p_checked = permCheck(request, "journal_add_regular", mode="json")

            if p_checked is not True:
                return p_checked 

            try:
                data = json.loads(request.body)
            except Exception:
                return JsonResponse({"status":"error","message": "Failed to create entry"})
            selected = data.get("selected", [])
            other_items = []
            if selected:
                for s in selected:
                    control = s.get("control")
                    if control == "summary":
                        continue
                    other_item = fetchObject(control,entity.fields)
                    if not other_item:
                        continue
                    if other_item.method == "none":
                        continue
                    if other_item.status == "disabled":
                        continue
                    other_items.append(other_item.token)

                sort_js = data.get("sorts")
                period_js = data.get("periods")
                fund_js = data.get("funds")
                account_js = data.get("accounts")
                tax_js = data.get("taxes")
                special_js = data.get("specials")
                unapproved_js = data.get("unapproved")
                depreciation_js = data.get("depreciation")

                accounts = getListAccounts(request,entity)
                accounts = accounts.filter(account_type=other)

                temp_date = datetime.strptime(depreciation_js, "%Y-%m-%d").date()

                month_end = date(
                    temp_date.year,
                    temp_date.month,
                    monthrange(temp_date.year, temp_date.month)[1]
                )
                fieldItems, last_period = other_helper_v2(request,entity,other,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js,temp_date)
                amortized = amortization_helper(request,entity,fieldItems,other_items,month_end)

                prior = entity.accounts.filter(account_type="prior").first()
                context = {     
                    "fieldItems": amortized,
                    "prior_account": prior
                }
                html_depreciation = render_to_string("other_panel_amortization_list.html",context,request)
                return JsonResponse({"html_depreciation":html_depreciation,"status":"success","message": "Depreciation loaded"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to load entry","error":str(e)})
    return JsonResponse({"status":"error","message": "Failed to load entry"})

def amortization_helper(request,entity,fieldItems,other_items,month_end):
    for i in fieldItems:
        fields = [x for x in i.data_list if x.pk in other_items]
        i.cost = i.impairment = i.depreciation = i.adjustment = i.prior_amortized = i.current_amortized = Decimal("0.00")
        for j in fields:
            if j.method == "none":
                continue
            if j.status == "disabled":
                continue
            if j.method == "straight":
                j.amortized = True
                j.prior_amortized, j.current_amortized, j.total_months, j.elapsed, j.elapsed_current = amort_straightline(request,entity,j,month_end)
                i.prior_amortized += j.prior_amortized
                i.current_amortized += j.current_amortized
                i.cost += j.cost
                i.impairment += j.impairment
                i.depreciation += j.depreciation
                i.adjustment += j.adjustment
    return fieldItems

def amort_straightline(request,entity,j,month_end):
    prior_value = Decimal("0.00")
    current_value = Decimal("0.00")
    elapsed_months = 0
    if j.account.account_type == "subsidiary":
        return prior_value, current_value, elapsed_months
    
    if not j.date_started or not month_end:
        return prior_value, current_value, elapsed_months
    
    cutoffs = getCutoffPeriod(request,entity,str(month_end))
    last_period, period_start, period_end = getPeriodRange(request,entity,cutoffs)

    cost = Decimal(j.cost or 0)
    adjustment = Decimal(j.adjustment or 0)
    impairment = Decimal(j.impairment or 0)
    accumulated = Decimal(j.depreciation or 0)
    salvage = Decimal(j.salvage or 0)
    life = int(j.life or 0)
    used_life = int(j.used_life or 0)
    if life <= 0:
        return prior_value, current_value, "", "", 0
    
    depreciable = cost + adjustment - impairment - accumulated - salvage

    total_months = life * 12


    start = j.date_started
    end = month_end
    elapsed_months = ((end.year - start.year) * 12 + (end.month - start.month) + 1)
    elapsed_months = min(elapsed_months,total_months)
    elapsed_months = max(0,elapsed_months)
    depreciable_months = max(0,elapsed_months - used_life)
    available_life = max(0,total_months - used_life)

    if depreciable <= 0:
        return prior_value, current_value, total_months, used_life, 0
    
    monthly_depreciation = ( depreciable / Decimal(available_life))

    if depreciable_months <= 0:
        return prior_value,current_value,total_months,used_life,0

    if start < period_start:
        prior_months = ((period_start.year - start.year) * 12 + (period_start.month - start.month))
        prior_months = max(0,min(prior_months,total_months))

        prior_depreciation_months = max(0,min(prior_months-used_life,depreciable_months))
        current_depreciation_months = max(0,depreciable_months-prior_depreciation_months)

        prior_value = monthly_depreciation * Decimal(prior_depreciation_months)
        current_value = monthly_depreciation * Decimal(current_depreciation_months)
    else:
        current_depreciation_months = depreciable_months
        current_value = monthly_depreciation * Decimal(current_depreciation_months)

    elapsed_current = depreciable_months


    return prior_value, current_value, total_months, used_life, elapsed_current

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_delete(request,other):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    if request.method == 'POST':

        p_checked = True
        if other == "subsidiary":
            p_checked = permCheck(request, "subsidiary_delete", mode="json")
        elif other == "inventory":
            p_checked = permCheck(request, "inventory_delete", mode="json")
        elif other == "property_inv":
            p_checked = permCheck(request, "property_inv_delete", mode="json")
        elif other == "property":
            p_checked = permCheck(request, "property_delete", mode="json")
        elif other == "intangible":
            p_checked = permCheck(request, "intangible_delete", mode="json")
        elif other == "bio":
            p_checked = permCheck(request, "bio_delete", mode="json")
        elif other == "progress":
            p_checked = permCheck(request, "progress_delete", mode="json")
        elif other == "others":
            p_checked = permCheck(request, "others_delete", mode="json")

        if p_checked is not True:
            return p_checked 

        other_token = request.POST.get("token")
        other_item = fetchObject(other_token,entity.fields)
        confirm = request.POST['confirm']
        try:
            with transaction.atomic():
                if other_item.name == confirm:
                    create_log(request,entity,other,"delete","",other_item)
                    other_item.delete()
                    return JsonResponse({"status":"success","message": "Item has been removed","reload":"ledger"})
        except ProtectedError as e:
            return JsonResponse({"status":"error","message": "Failed to remove item","error": "Item is protected"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to remove item","error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to remove item"})



@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("merge_data")
def merge_data(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    s = None
    message = ""
    if request.method == "POST":
        source = request.POST.get("source")
        target = request.POST.get("target")
        type = request.POST.get("type")
        account = request.POST.get("account")
        tax = request.POST.get("tax")
        fund_js = request.POST.get("funds")
        special_js = request.POST.get("specials")

        fund = fetchObject(fund_js,entity.funds)
        special = fetchObject(special_js,entity.specials)

        entries = entity.entries.all()
        receipts = entity.receipts.all()
        if fund:
            entries = entries.filter(entry_journal__journal_fund=fund)
            receipts = receipts.filter(receipts_journal__journal_fund=fund)
        if special:
            entries = entries.filter(entry_special=special)
            receipts = receipts.filter(receipts_special=special)

        locked=getLockedDate(request,entity)
        if locked:
            l_checked = permCheck(request, "bypass_locked_date", mode="json")
            if l_checked is not True:
                entries = entries.filter(entry_journal__journal_date__gt=locked)
                receipts = receipts.filter(receipts_journal__journal_date__gt=locked)

        a_checked = permCheck(request, "approved_edit", mode="json")
        if a_checked is not True:
            entries = entries.exclude(entry_journal__journal_approved_status="approved")
            receipts = receipts.exclude(receipts_journal__journal_approved_status="approved")
        
        try:
            if type in ["subsidiary","inventory","property_inv","property","intangible","bio","progress","others"]:
                source = fetchObject(source,entity.fields)
                target = fetchObject(target,entity.fields)
                if not source or not target:
                    raise Exception("Source and target is required")
                if source == target:
                    raise Exception("Source and target cannot be the same")
                if not source.account == target.account:
                    raise Exception("Source and target account must be the same")
                with transaction.atomic():
                    entries.filter(entry_control=source).update(entry_control=target)
                    receipts.filter(receipts_control=source).update(receipts_control=target)
                    create_log(request,entity,"merged","update",type,f"From ({source.code} {source.name}) To ({target.code} {target.name})")
                    if not entity.entries.filter(entry_control=source).exists() and not entity.receipts.filter(receipts_control=source).exists():
                        source.delete()
                    s = "success"
                    message = "Data merged"
            elif type == "account":
                pass
            elif type == "group":
                pass
            elif type == "cashflow":
                pass
            elif type == "tax":
                if not source or not target:
                    raise Exception("Source and target is required")
                if source == target:
                    raise Exception("Source and target cannot be the same")
                with transaction.atomic():
                    entries.filter(entry_tax_name=source).update(entry_tax_name=target)
                    receipts.filter(receipts_tax_name=source).update(receipts_tax_name=target)
                    create_log(request,entity,"merged","update",type,f"From ({source}) To ({target})")
                    s = "success"
                    message = "Data merged"
            else:
                raise Exception("Cannot determine what to update")
        except Exception as e:
            return JsonResponse({"status": "error","message": "Failed to update fields","error": str(e)})
        account_js=account
        tax_js=tax
    else:
        type = request.GET.get("type")
        account_js = request.GET.get("accounts")
        tax_js = request.GET.get("taxes")
        fund_js = request.GET.get("funds")
        special_js = request.GET.get("specials")
    period_js=None
    unapproved_js=None
    sort_js=None

    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","specials","accounts","taxes"])

    if type in ["subsidiary","inventory","property_inv","property","intangible","bio","progress","others"]:      
        fieldItems, _ = other_helper_v2(request,entity,type,accounts,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
        context = {"data": fieldItems,"type":type, "account": account_js}
    elif type == "account":
        pass
    elif type == "group":
        pass
    elif type == "cashflow":
        pass
    elif type == "tax":
        fieldItems, _ = other_helper(request,entity,type,taxes,tax_js,period_js,fund_js,special_js,True)
        context = {"data": fieldItems,"type":type, "account": account_js}
    else:
        return JsonResponse({"status": "error", "message": "Cannot determine what to update"})
    html_merge = render_to_string("merge_modal.html",context,request=request)
    result = {"html_merge":html_merge,"status":s,"message":message}
    return JsonResponse(result)
