from bs4 import BeautifulSoup
from collections import defaultdict
from datetime import datetime, timedelta, date
from decimal import Decimal
from django.db.models import Sum,F,Value,DecimalField,Exists,OuterRef,Q,Subquery,Case,When,Count,IntegerField,Min,CharField
from django.db.models.deletion import ProtectedError
from django.db.models.functions import Coalesce, Cast, Replace
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from .dashboard_ledger import get_tb, get_ledger, get_entries as get_entries_ledger, get_entries_4
from .dashboard_others import other_helper,get_entries,other_helper_v2,get_entries_v2,get_entries_v3,get_entries_v4,get_entries_v5
from .dashboard_recon_bank import get_bank_recon
from .dashboard_form import formHelper
from .journal_engine import MainInfo,JournalInfo,JournalEntry,CashflowEntry, PerformanceEntry, DeleteEntry
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getSub,getReportDate,getReportDate2,getPeriodRange,getPriorPrior2CurrentPeriod,getCutoffPeriod,getFundLabel,getJournalLabel,getCutoffRange2
from .unified_functions_main import getList, getListCutoffs, getListBooks, getListForms
from .utils.decorators import perm_required,rate_limit
import json
import zlib
import uuid

MAPPING = {
        'entity': 'name',
        'address_1': 'address_1',
        'address_2': 'address_2',
        'address_3': 'address_3',
        'address_4': 'address_4',
        'asset': 'asset',
        'liability': 'liability',
        'equity': 'equity',
        'pl': 'pl',
        'oci': 'oci',
        'operating': 'operating',
        'investing': 'investing',
        'financing': 'financing',
        'position': 'position',
        'performance': 'performance',
        'equity': 'equity',
        'cashflow': 'cashflow',
        'notes': 'notes',
        'types': 'journal',
        'types2': 'journal_bank',
        'ledger': 'ledger',
        'subsidiary': 'subsidiary',
        'property': 'property',
        'tb': 'tb',
        'performance_prefix': 'performance_prefix',
        'equity_prefix': 'equity_prefix',
        'cashflow_prefix': 'cashflow_prefix',
        'notes_prefix': 'notes_prefix',
        'journal_prefix': 'journal_prefix',
        'ledger_p_prefix': 'ledger_p_prefix',
        'ledger_n_prefix': 'ledger_n_prefix',
        'subsidiary_prefix': 'subsidiary_prefix',
        'property_prefix': 'property_prefix',
        'tb_prefix': 'tb_prefix',
        'signatory':'signatory',
        'signatory_position':'signatory_position',
    }

def getMain(request,entity):
    main = MainInfo(entity).get_info()
    sub = {}
    mapping = MAPPING

    try:
        data = json.loads(request.body)
    except ValueError:
        data = request.POST
    for p_key, value in data.items():
        if p_key == "types":
            match value:
                case "general":
                    main[mapping["types"]] = "General Journal"
                case "liquidation":
                    main[mapping["types"]] = "Liquidation Journal"
                case "cash":
                    main[mapping["types"]] = "Cash Disbursement Journal"
                case "beginning":
                    main[mapping["types"]] = "Beginning Balance"
                case "collection":
                    main[mapping["types"]] = "Cash Receipts Journal"
                case _:
                    bank = fetchObject(value,entity)
                    if bank:
                        main[mapping["types"]] = "Check Disbursement Journal"
                        main[mapping["types2"]] = bank.bank_name
            sub["types"] = value
        elif p_key in mapping:
            if value:
                main[mapping[p_key]] = value

        elif p_key not in main:
            sub[p_key] = value

    return main, sub

def getMain2(request,entity):
    main = MainInfo(entity).get_info_request(request)
    return main

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def report_view(request,report):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
        
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["funds","specials","taxes","banks","accounts","cumulative"])

    books = getListBooks(request,entity,"common")
    cutoffs = getListCutoffs(request,entity)
    forms = getListForms(request,entity)
    main,sub = getMain(request,entity)
    main_request = getMain2(request,entity)
    rendered = {
        "report": report,
        "entity": entity,
        "forms": forms,
        "books": books,
        "funds": funds,
        "specials": specials,
        "banks": banks,
        "taxes": taxes,
        "periods": entity.periods,
        "cutoffs": cutoffs,
        "profile": request.user.profile.fullname,
        "position": request.user.profile.position,
        "year": now().year,
    }
    
    form_item = {}
    form_rows = []

    match report:
        case "tb":
            breadcrumbs = updateBreadcrumbs(request, "Trial Balance Report", url=reverse('report_view',args=[report]))
            report_form = "forms/tb_companion.html"
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            zero_js = getSub("zeroes",sub)
            expand_js = getSub("expands",sub)
            closing_js = getSub("closings",sub)
            unapproved_js = getSub("unapproved",sub)
            
            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)
            
            period = readToken(request,cutoff_js) if cutoff_js else None
            period_js = period.split("-")[0] if period else None

            account_list,control_list,total_debit,total_credit,last_period = get_tb(request,entity,banks,taxes,accounts,cumulative,period_js,cutoff_js,fund_js,special_js,zero_js,unapproved_js,expand_js,closing_js)
            report_date = getReportDate(request,cutoff_js)

            rendered.update({
                "form_item": json.dumps(form_item),
                "form_rows": json.dumps(form_rows),
                "report_form": report_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "accounts": account_list,
                "controls": control_list,
                "expand": expand_js,
                "debit": total_debit, 
                "credit": total_credit,
                "unapproved": unapproved_js,
                "main": main,
            })
            rendered.update({
                "title": "Trial Balance Report",
                "report_url": "report_print",
                "report_message": "Add Trial Balance Report",
                "breadcrumbs":breadcrumbs,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "bank_recon":
            report_form = "forms/bank_recon_companion.html"
            report_form_2 = "forms/bank_recon_companion_annex.html"
            cutoff_js = getSub("cutoffs",sub)
            bank_js = getSub("banks",sub)
            expand_js = getSub("expands",sub)
            unapproved_js = getSub("unapproved",sub)
            
            bank = fetchObject(bank_js,banks)
            report_bank = f"{bank.bank_account_number} {bank.bank_name}" if bank else ""

            period = readToken(request,cutoff_js) if cutoff_js else None
            period_js = period.split("-")[0] if period else None
            recon = get_bank_recon(request,entity,cutoff_js,bank_js,unapproved_js)
            report_date = getReportDate(request,cutoff_js)
            cutoff = readToken(request,cutoff_js)
            start_date,end_date = getCutoffRange2(request,entity,cutoff)
            rendered.update({
                "report_form": report_form,
                "report_start": start_date,
                "report_end": end_date,
                "report_bank": report_bank,
                "recon": recon,
                "expand": expand_js,
                "unapproved": unapproved_js,
                "main_request": main_request,
                "main": main,
            })
            rendered.update({
                "title": "Bank Reconciliation Statement",
                "report_url": "report_print",
                "report_message": "Add Bank Reconciliation Statement",
            })
 
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                recon_pages = []
                html = render_to_string(report_form, rendered)
                recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                annex = 0
                if recon:
                    if recon["cm"]:
                        annex += 1
                        html = render_to_string(report_form_2, {**rendered,"annex":annex,"reconType":"cm"})
                        recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                    if recon["dm"]:
                        annex += 1
                        html = render_to_string(report_form_2, {**rendered,"annex":annex,"reconType":"dm"})
                        recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                    if recon["book_others"]:
                        annex += 1
                        html = render_to_string(report_form_2, {**rendered,"annex":annex,"reconType":"book_others"})
                        recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                    if recon["dit"]:
                        annex += 1
                        html = render_to_string(report_form_2, {**rendered,"annex":annex,"reconType":"dit"})
                        recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                    if recon["oc"]:
                        annex += 1
                        html = render_to_string(report_form_2, {**rendered,"annex":annex,"reconType":"oc"})
                        recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                    if recon["bank_others"]:
                        annex += 1
                        html = render_to_string(report_form_2, {**rendered,"annex":annex,"reconType":"bank_others"})
                        recon_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
 
                html = "".join(recon_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "position":
            breadcrumbs = updateBreadcrumbs(request, "Statement of Financial Position", url=reverse('report_view',args=[report]))
            rendered.update({
                "title": "Statement of Financial Position",
                "report_url": "report_print",
                "breadcrumbs":breadcrumbs,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "performance":
            breadcrumbs = updateBreadcrumbs(request, "Statement of Financial Performance", url=reverse('report_view',args=[report]))
            report_form = "forms/performance_companion.html"
            form_js = getSub("forms", sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            zero_js = getSub("zeroes",sub)
            expand_js = getSub("expands",sub)
            closing_js = getSub("closings",sub)
            unapproved_js = getSub("unapproved",sub)
            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            period = readToken(request,cutoff_js) if cutoff_js else None
            period_js = period.split("-")[0] if period else None

            performance_list = get_performance(request,entity,form_js,period_js,cutoff_js,fund_js,special_js,zero_js,unapproved_js,closing_js)
            report_date = getReportDate(request,cutoff_js)

            rendered.update({
                "report_form": report_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "performance_list": performance_list,
                "unapproved": unapproved_js,
                "main": main,
            })
            
            rendered.update({
                "title": "Statement of Financial Performance",
                "report_url": "report_print",
                "breadcrumbs":breadcrumbs,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "equity":
            breadcrumbs = updateBreadcrumbs(request, "Statement in Changes in Equity", url=reverse('report_view',args=[report]))
            rendered.update({
                "title": "Statement in Changes in Equity",
                "report_url": "report_print",
                "breadcrumbs":breadcrumbs,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "cashflow":
            breadcrumbs = updateBreadcrumbs(request, "Statement of Cash Flows", url=reverse('report_view',args=[report]))
            report_form = "forms/cf_companion.html"
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            zero_js = getSub("zeroes",sub)
            expand_js = getSub("expands",sub)
            closing_js = getSub("closings",sub)
            unapproved_js = getSub("unapproved",sub)
            
            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            period = readToken(request,cutoff_js) if cutoff_js else None
            period_js = period.split("-")[0] if period else None

            cashflow_list = get_cashflow(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js)
            report_date = getReportDate(request,cutoff_js)
            rendered.update({
                "form_item": json.dumps(form_item),
                "form_rows": json.dumps(form_rows),
                "report_form": report_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "cashflow_list": cashflow_list,
                "unapproved": unapproved_js,
                "main": main,
            })

            rendered.update({
                "title": "Statement of Cash Flow",
                "report_url": "report_print",
                "report_message": "Add Cash Flow Report",
                "breadcrumbs":breadcrumbs,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "note":
            breadcrumbs = updateBreadcrumbs(request, "Notes to Financial Statements", url=reverse('report_view',args=[report]))
            rendered.update({
                "title": "Notes to Financial Statements",
                "report_url": "dashboard",
                "breadcrumbs":breadcrumbs,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html, "report": report})
        case "journal":
            type_js = getSub("types",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)

            period = readToken(request,cutoff_js) if cutoff_js else None
            period_js = period.split("-")[0] if period else None
            
            journal_rows,recap_rows,head,total,start_date,end_date,type = getJournals(request,entity,period_js,cutoff_js,fund_js,special_js,type_js,unapproved_js)
            if type == "collection":
                report_form = "forms/journal_companion_collection.html"
            elif type in ["general","beginning"]:
                report_form = "forms/journal_companion_general.html"
            else:
                report_form = "forms/journal_companion_cash.html"

            report_fund = fetchObject(fund_js,funds)
            recap = {}
            rendered.update({
                "title": "Journal Report",
                "report_form": report_form,
                "report_start": start_date,
                "report_end": end_date,
                "report_fund": report_fund,
                "report_url": "report_journal",
                "report_message": "Add Journal",
                "accounts": accounts,
                "specials": specials,
                "journals": journal_rows,
                "recaps": recap_rows,
                "head": head,
                "total": total,
                "books": books,
                "recap": recap,
                "unapproved": unapproved_js,
                "main": main,
            })
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                html = render_to_string(report_form, rendered)
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_body": html, "report": report})

        case "ledger":
            report_form = "forms/ledger_companion.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            zero_js = True
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)
            
            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            ledger_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)

                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue
                        ledger_rows = get_ledger(request,entity,banks,taxes,accounts,cumulative,period_js,cutoff_js,fund_js,special_js,control_js,unapproved_js,account)
                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": ledger_rows,
                                "account": account,
                                "unapproved": unapproved_js
                            },
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                            "control_name": getattr(account, "control_name", "")
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            rendered.update({
                "title": "Ledger Report",
                "report_url": "report_ledger",
                "report_message": "Add General Ledger Report",
                "accounts": account_list,
                "controls": control_list,
                "debit": total_debit, 
                "credit": total_credit,
            })

        case "tax":
            report_form = "forms/tax_companion.html"
            summary_form = "forms/tax_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)

            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            tax_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    taxes_js = getSub("accounts",sub)
                    tax = fetchObject(taxes_js,taxes)
                    if tax:
                        tax_account = taxes.filter(pk=tax.token)
                        taxes, last_period = other_helper(request,entity,report,tax_account,taxes_js,period_js,fund_js,special_js,unapproved_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "taxes":taxes,
                                "tax": tax,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        tax_data.append({
                            "tax_code": tax.tax_code,
                            "tax_name": tax.tax_name,
                        })
                if selected:
                    for s in selected:
                        taxes_js = s.get("account")
                        control_js = s.get("control")
                        tax = fetchObject(taxes_js,taxes)
                        if not tax:
                            continue
                        if control_js == "summary":
                            tax_account = taxes.filter(pk=tax.token)
                            taxes, last_period = other_helper(request,entity,report,tax_account,taxes_js,period_js,fund_js,special_js,unapproved_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "taxes":taxes,
                                    "tax": tax,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            tax_data.append({
                                "tax_code": tax.tax_code,
                                "tax_name": tax.tax_name,
                            })
                            continue

                        control = control_js
                        if not control:
                            continue
                        
                        item_rows = get_entries_v4(request,entity,tax,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js)
                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "tax": tax,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        tax_data.append({
                            "tax_code": tax.tax_code,
                            "tax_name": tax.tax_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"taxes": tax_data})
            #endcopy

        case "subsidiary":
            report_form = "forms/subsidiary_companion.html"
            summary_form = "forms/subsidiary_companion_summary.html"
            sort_js = "name"
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)

            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "inventory":
            report_form = "forms/inventory_companion.html"
            summary_form = "forms/inventory_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
                        
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v3(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "property":
            report_form = "forms/property_companion.html"
            summary_form = "forms/property_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
            
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v2(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "property_inv":
            report_form = "forms/property_companion.html"
            summary_form = "forms/property_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
                        
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v2(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "intangible":
            report_form = "forms/property_companion.html"
            summary_form = "forms/property_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
                        
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v2(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "bio":
            report_form = "forms/property_companion.html"
            summary_form = "forms/property_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
                        
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v2(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "progress":
            report_form = "forms/property_companion.html"
            summary_form = "forms/property_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
                        
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v2(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy

        case "others":
            report_form = "forms/property_companion.html"
            summary_form = "forms/property_companion_summary.html"
            sort_js = getSub("sorts",sub)
            period_js = getSub("periods",sub)
            cutoff_js = getSub("cutoffs",sub)
            fund_js = getSub("funds",sub)
            special_js = getSub("specials",sub)
            unapproved_js = getSub("unapproved",sub)
            previous_js = getSub("previous",sub)
                        
            #copy
            report_date = ""
            last_period, period_start, period_end = getPeriodRange(request,entity,period_js)

            for c in entity.cutoffs_all:
                if not (period_start <= c["date"] <= period_end):
                    continue
                report_date = c["date"]
                if c.get("last"):
                    break

            report_date = getReportDate(request,makeToken(request,str(report_date)))

            item_rows = []
            ledger_pages = []
            account_data  = []

            report_fund = fetchObject(fund_js,funds)
            report_special = fetchObject(special_js,specials)

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if not selected:
                    account_js = getSub("accounts",sub)
                    account = fetchObject(account_js,accounts)
                    if account:
                        control_account = accounts.filter(pk=account.token)
                        control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                        html = render_to_string(
                            summary_form,
                            {
                                **rendered,
                                "accounts":control_accounts,
                                "account": account,
                                "other": report
                            }
                        )
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                if selected:
                    for s in selected:
                        account_js = s.get("account")
                        control_js = s.get("control")

                        account = fetchObject(account_js,accounts)
                        if not account:
                            continue

                        if control_js == "summary":
                            control_account = accounts.filter(pk=account.token)
                            control_accounts, last_period = other_helper_v2(request,entity,report,control_account,account_js,period_js,fund_js,special_js,unapproved_js,sort_js)
                            html = render_to_string(
                                summary_form,
                                {
                                    **rendered,
                                    "accounts":control_accounts,
                                    "account": account,
                                    "other": report
                                }
                            )
                            ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                            account_data.append({
                                "account_code": account.account_code,
                                "account_name": account.account_name,
                            })
                            continue

                        control = fetchObject(control_js,entity.fields)
                        if not control:
                            continue
                        
                        item_rows = get_entries_v2(request,entity,report,control,last_period,period_start,period_end,fund_js,special_js,unapproved_js,previous_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": account,
                                "control": control,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                        account_data.append({
                            "account_code": account.account_code,
                            "account_name": account.account_name,
                        })
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html,"accounts": account_data})
            #endcopy
            
        case "accountable":
            report_form = "forms/accountability_companion.html"
            summary_form = None
            period_js = None
                        
            #copy
            report_date = date.today().strftime("%B %d %Y")
            report_fund = None
            report_special = None

            item_rows = []
            ledger_pages = []

            rendered.update({
                "report_form": report_form,
                "summary_form": summary_form,
                "report_date": report_date,
                "report_fund": report_fund,
                "report_special": report_special,
                "report_year": period_js,
                "main": main,
            })

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                selected = getSub("selected",sub)
                if selected:
                    for s in selected:
                        accountable_js = s.get("account")
                        
                        item_rows,accountable = get_entries_v5(request,entity,accountable_js)

                        html = render_to_string(
                            report_form,
                            {
                                **rendered,
                                "ledgers": item_rows,
                                "account": accountable,
                                "other": report,
                            },
                        )
                        
                        ledger_pages.append(f"""<div class="ledger-page page-break">{html}</div>""")
                html = "".join(ledger_pages)
                tab_id = request.headers.get("X-Report-Tab", "")
                cache_key = f"preview_{report}_{tab_id}"
                request.session[cache_key] = zlib.compress(html.encode("utf-8")).hex()
                return JsonResponse({"html_select": html})
            #endcopy
        case _:
            pass
    
    return render(request, "report_panel.html",rendered)

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def report_list(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    reports = entity.printed.all()
    for i in reports:
        if i.report_type == "jev":
            i.report_label = "Journal Entry Voucher"
        elif i.report_type == "journal":
            i.report_label = "Journal"
        elif i.report_type == "tb":
            i.report_label = "Trial Balance"
        elif i.report_type == "position":
            i.report_label = "Financial Position"
        elif i.report_type == "performance":
            i.report_label = "Financial Performance"
        elif i.report_type == "equity":
            i.report_label = "Equity Changes"
        elif i.report_type == "note":
            i.report_label = "Notes"
        elif i.report_type == "ledger":
            i.report_label = "General Ledger"
        elif i.report_type == "subsidiary":
            i.report_label = "Subsidiary Ledger"
        elif i.report_type == "inventory":
            i.report_label = "Inventory Ledger"
        elif i.report_type == "property":
            i.report_label = "Property Ledger"
        elif i.report_type == "property_inv":
            i.report_label = "Investment Property Ledger"
        elif i.report_type == "intangible":
            i.report_label = "Intangible Property Ledger"
        elif i.report_type == "bio":
            i.report_label = "Biological Assets Ledger"
        elif i.report_type == "progress":
            i.report_label = "Construction in Progress Ledger"
        elif i.report_type == "others":
            i.report_label = "Other Assets Ledger"
        elif i.report_type == "accountable":
            i.report_label = "Accountability Summary"

        i.report_name = i.report_creator.fullname

    token = request.GET.get("token")
    limit = request.GET.get("limit")
    report = fetchObject(token,entity.printed)
    
    breadcrumbs = updateBreadcrumbs(request, "Generated Reports", url=reverse('report_list'))
    
    rendered = {
        "reports": reports,
        "year": now().year,
        "breadcrumbs": breadcrumbs
    }

    if report:
        html = zlib.decompress(report.report_html).decode("utf-8")
        soup = BeautifulSoup(html, "html.parser")

        # prepared_names = soup.find_all(class_="prepared-name")
        # prepared_positions = soup.find_all(class_="prepared-position")

        # certified_names = soup.find_all(class_="certified-name")
        # certified_positions = soup.find_all(class_="certified-position")

        # for field in prepared_names:
        #     field["value"] = report.report_creator.fullname if report.report_creator else ""

        # for field in prepared_positions:
        #     field["value"] = report.report_creator.position if report.report_creator else ""

        # for field in certified_names:
        #     field["value"] = report.report_approver.position if report.report_approver else ""

        # for field in certified_positions:
        #     field["value"] = report.report_approver.position if report.report_approver else ""

        body_html = str(soup)
        document_head = f"""
                    <link rel="stylesheet" href="{static('bootstrap/css/bootstrap.min.css')}">
                    """
        full_html = f"""
                    <html>
                    <head>
                        <title>{report.token} | {timezone.localtime(report.report_created)}</title>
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
                    <body>{body_html}</body>
                    </html>
                    """

        return HttpResponse(full_html) 

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("report_list_panel.html", rendered, request=request)
        return JsonResponse({"html_body": html_body})
    
    if limit and limit == "none":
        html_modal = render_to_string("report_list_panel_modal.html", rendered, request=request)
        return JsonResponse({"html_modal": html_modal})  

    reports = reports.order_by("-report_created")[:100]
    return render(request, "report_list_panel.html",rendered)
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def report_print(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        main,sub = getMain(request,entity)
        period_js = getSub("periods",sub)
        cutoff_js = getSub("cutoffs",sub)
        fund_js = getSub("funds",sub)
        special_js = getSub("specials",sub)
        type_js = getSub("types",sub)
        report_js = getSub("report",sub)

        if not report_js in ["journal","tb","position","performance","equity","cashflow","note","ledger","tax","subsidiary","inventory","property","property_inv","intangible","bio","progress","others","accountable","bank_recon"]:
            raise Exception("Failed to print report")

        if report_js == "journal":
            report_label = "Journal"
        elif report_js == "tb":
            report_label = "Trial Balance"
        elif report_js == "position":
            report_label = "Financial Position"
        elif report_js == "performance":
            report_label = "Financial Performance"
        elif report_js == "equity":
            report_label = "Equity Changes"
        elif report_js == "cashflow":
            report_label = "Cash Flow"
        elif report_js == "note":
            report_label = "Notes"
        elif report_js == "ledger":
            report_label = "General Ledger"
        elif report_js == "tax":
            report_label = "Tax Ledger"
        elif report_js == "subsidiary":
            report_label = "Subsidiary Ledger"
        elif report_js == "inventory":
            report_label = "Inventory Ledger"
        elif report_js == "property":
            report_label = "Property Ledger"
        elif report_js == "property_inv":
            report_label = "Investment Property Ledger"
        elif report_js == "intangible":
            report_label = "Intangible Property Ledger"
        elif report_js == "bio":
            report_label = "Biological Assets Ledger"
        elif report_js == "progress":
            report_label = "Construction in Progress Ledger"
        elif report_js == "others":
            report_label = "Other Assets Ledger"
        elif report_js == "accountable":
            report_label = "Accountability Summary"
        elif report_js == "bank_recon":
            report_label = "Bank Reconciliation"

        report_fund = fetchObject(fund_js,entity.funds)
        report_special = fetchObject(special_js,entity.specials)
        report_fund_name = f"{report_fund.fund_code} {report_fund.fund_name}" if report_fund else "not specified"
        report_special_name = f"{report_special.special_code} {report_special.special_name}" if report_special else "not specified"


        if report_js == "tb" or report_js == "cashflow" or report_js == "bank_recon":
            report_date = getReportDate(request,cutoff_js)
        elif report_js == "journal":
            report_date = getReportDate(request,cutoff_js)
            match type_js:
                case "cash":
                    report_type_name = "Cash Disbursement Journal"
                case "liquidation":
                    report_type_name = "Liquidation Journal"
                case "general":
                    report_type_name = "General Journal"
                case "beginning":
                    report_type_name = "Beginning Balance"
                case "collection":
                    report_type_name = "Cash Receipts Journal"
                case _:
                    bank = fetchObject(type_js,entity)
                    bank_label = bank.bank_name if bank else "bank not specified"
                    report_type_name = f"Check Disbursement Journal - {bank_label}" 
        else:
            report_date = getReportDate2(request,entity,period_js)


        tab_id = request.headers.get("X-Report-Tab", "")
        cached = request.session.get(f"preview_{report_js}_{tab_id}")

        if not cached:
            raise Exception("No preview found")

        compressed_html = bytes.fromhex(cached)

        if report_js == "journal":
            report_description = f"(Report Date: {report_date}) (Fund: {report_fund_name}) (Special Account: {report_special_name}) (Journal Type: {report_type_name})"
        else:
            report_description = f"(Report Date: {report_date}) (Fund: {report_fund_name}) (Special Account: {report_special_name})"

        report = entity.printed.create(
            report_html = compressed_html,
            report_type = report_js,
            report_description = report_description,
            report_creator = request.user.profile,
            entity_id = request.entity.token
        )

        if report:
            return JsonResponse({"status": "success", "token": str(report.token), "report_url": reverse("report_list")})
        else:
            raise Exception(f"Failed to print {report_label}")
    except Exception as e:
        return JsonResponse({"status": "error", "message": f"Failed to print report","error":str(e)})
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def report_jev(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        main,sub = getMain(request,entity)
        token = getSub("token",sub)
        journal = fetchObject(token,entity.journals)
        if journal:
            compressed_html = getJEV(request,entity,journal)

            report = entity.printed.create(
                report_html = compressed_html,
                report_type = "jev",
                report_description = f"{journal.journal_date}__{journal.journal_jev}",
                report_creator = request.user.profile,
                entity_id = request.entity.token
            )
        if report:
            return JsonResponse({"status": "success", "token": str(report.token), "report_url": reverse("report_list")})
        else:
            raise Exception("Failed to add journal entry report")
    except Exception as e:
        return JsonResponse({"status": "error", "message": "Failed to add journal entry report","error":str(e)})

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

    
def getJournals(request,entity,period_js,cutoff_js,fund_js,special_js,type_js,unapproved_js):  

    type = type_js or None
    if not type:
        return [], None, None, None, None, None, None
    try:  
        if period_js:
            for p in entity.periods:
                if str(p["year"]) == str(period_js):
                    last_period = p
                    period_start = last_period["start"]
                    period_end = last_period["end"]
                    break
        else:
            if entity.periods:
                last_period = entity.periods[-1]
                period_start = last_period["start"]
                period_end = last_period["end"]

        
        cutoff = readToken(request,cutoff_js) 
        end_cutoff = datetime.strptime(cutoff, "%Y-%m-%d").date()
        start_cutoff = period_start
        for c in entity.cutoffs_all:
            if c["date"] == end_cutoff:
                break
            start_cutoff = c["date"] + timedelta(days=1)

        if not start_cutoff or not end_cutoff:
            return [], None, None, None, start_cutoff, end_cutoff, type
        

        fund = fetchObject(fund_js,entity.funds)
        if not fund:
            return [], None, None, None, start_cutoff, end_cutoff, type
        
    except Exception:
        return [], None, None, None, None, None, type

    journals = entity.journals.filter(journal_date__range=(start_cutoff,end_cutoff),journal_type=type,journal_fund=fund)
    if not unapproved_js in ["true",True]:
        journals = journals.filter(journal_approved_status="approved")

    journal_rows = []
    if type == "collection":
        journal_rows, recap_rows, head, total = getJournalsCollection(request,entity,journals,type)
    else:
        journal_rows, recap_rows, head, total = getJournalsCash(request,entity,journals,type)
        
    return journal_rows, recap_rows, head, total, start_cutoff, end_cutoff, type

def getJournalsCollection(request,entity,journals,type,detailed=False):
    journal_rows = []
    recap_rows = []
    main,sub = getMain(request,entity)
    cd1 = main["crj_col_d1"]
    cc1 = main["crj_col_c1"]
    cc2 = main["crj_col_c2"]
    cc3 = main["crj_col_c3"]
    cd1s = main["crj_col_d1_s"]
    cc1s = main["crj_col_c1_s"]
    cc2s = main["crj_col_c2_s"]
    cc3s = main["crj_col_c3_s"]
    cd1b = main["crj_col_d1_b"]
    cc1b = main["crj_col_c1_b"]
    cc2b = main["crj_col_c2_b"]
    cc3b = main["crj_col_c3_b"]
    dd1 = main["crj_dep_d1"]
    dc1 = main["crj_dep_c1"]
    dd1s = main["crj_dep_d1_s"]
    dc1s = main["crj_dep_c1_s"]
    dd1b = main["crj_dep_d1_b"]
    dc1b = main["crj_dep_c1_b"]

    head = {
        "cd1": fetchObject(cd1,entity.accounts),
        "cc1": fetchObject(cc1,entity.accounts),
        "cc2": fetchObject(cc2,entity.accounts),
        "cc3": fetchObject(cc3,entity.accounts),
        "cd1s": fetchObject(cd1s,entity.specials),
        "cc1s": fetchObject(cc1s,entity.specials),
        "cc2s": fetchObject(cc2s,entity.specials),
        "cc3s": fetchObject(cc3s,entity.specials),
        "cd1b": fetchObject(cd1b,entity),
        "cc1b": fetchObject(cc1b,entity),
        "cc2b": fetchObject(cc2b,entity),
        "cc3b": fetchObject(cc3b,entity),
        "dd1": fetchObject(dd1,entity.accounts),
        "dc1": fetchObject(dc1,entity.accounts),
        "dd1s": fetchObject(dd1s,entity.specials),
        "dd1b": fetchObject(dd1b,entity),
        "dc1s": fetchObject(dc1s,entity.specials),
        "dc1b": fetchObject(dc1b,entity),
    }

    total = {
        "cd1": 0, 
        "cc1": 0, "cc2": 0, "cc3": 0,
        "csd": 0, "csc": 0,
        "dd1": 0, "dc1": 0,
        "dsd": 0, "dsc": 0,
    }

    recap = defaultdict(lambda: {
        "account": "",
        "special": "",
        "control": "",
        "a_l": "",
        "a_lc": "",
        "p_l": "",
        "p_lc": "",
        "c_l": "",
        "c_lc": "",
        "debit": 0,
        "credit": 0,
    })


    cd1c = str(x) if (x := fetchObject(cd1b, entity, "token")) is not None else None
    cc1c = str(x) if (x := fetchObject(cc1b, entity, "token")) is not None else None
    cc2c = str(x) if (x := fetchObject(cc2b, entity, "token")) is not None else None
    cc3c = str(x) if (x := fetchObject(cc3b, entity, "token")) is not None else None
    dd1c = str(x) if (x := fetchObject(dd1b, entity, "token")) is not None else None
    dc1c = str(x) if (x := fetchObject(dc1b, entity, "token")) is not None else None

    def getAmount(rows,remittance_type):
        columns = []
        sundries_col = []
        sundries_dep = []
        row_cd1 = 1
        row_cc1 = 1
        row_cc2 = 1
        row_cc3 = 1
        row_cs = 1

        row_dd1 = 1
        row_dc1 = 1
        row_ds = 1


        for re in rows:
            if detailed:
                r = re
            else:
                r = re.entry
            account = str(r.entry_account_id)
            special = str(r.entry_special_id)
            if r.entry_account.account_type == "bank":
                bank = str(r.entry_bank_id)
                tax = ""
                control = str(r.entry_bank_id)
                cc = fetchObject(control, entity.banks)
            elif r.entry_account.account_type == "tax":
                bank = ""
                tax = str(r.entry_tax_id)
                control = str(r.entry_tax_id)
                cc = fetchObject(control, entity.taxes)
            else:
                bank = ""
                tax = ""
                control = str(None)
                cc = ""
                
            if detailed:
                debit = r.entry_amount_debit or 0
                credit = r.entry_amount_credit or 0 
            else:
                debit = re.debit or 0
                credit = re.credit or 0 

            key = (account, control, special)
            ac = fetchObject(account, entity.accounts)
            sc = fetchObject(special, entity.specials)

            control_name = ""
            control_code = ""
            if ac:
                if ac.account_type == "bank":
                    control_name = cc.bank_name if cc else ""
                    control_code = cc.bank_code if cc else ""
                elif ac.account_type == "tax":
                    control_name = cc.tax_name if cc else ""
                    control_code = cc.tax_code if cc else ""

            if "entries" not in recap[key]:
                recap[key]["entries"] = []
            if re.subsidiary:
                for sub in re.subsidiary:
                    recap[key]["entries"].append(str(sub.entry.token))

            recap[key]["account"] = account
            recap[key]["special"] = special
            recap[key]["control"] = control
            recap[key]["a_l"] = ac.account_name if ac else ""
            recap[key]["a_lc"] = ac.account_code if ac else ""
            recap[key]["p_l"] = sc.special_name if sc else ""
            recap[key]["p_lc"] = sc.special_code if sc else ""
            recap[key]["c_l"] = control_name
            recap[key]["c_lc"] = control_code
            recap[key]["debit"] += debit
            recap[key]["credit"] += credit

            if remittance_type == "col":
                added_d = False
                added_c = False
                if account == cd1 and (not cc1s or special == cd1s) and (not cd1c or control == cd1c):
                    if debit != 0:
                        added_d = True
                        columns.append({"row": row_cd1, "column": "cd1", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": debit, "credit": 0})
                        row_cd1 += 1

                if account == cc1 and (not cc1s or special == cc1s) and (not cc1c or control == cc1c):
                    if credit != 0:
                        added_c = True
                        columns.append({"row": row_cc1, "column": "cc1", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": 0, "credit": credit})
                        row_cc1 += 1

                if account == cc2 and (not cc2s or special == cc2s) and (not cc2c or control == cc2c):
                    if credit != 0:
                        added_c = True
                        columns.append({"row": row_cc2, "column": "cc2", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": 0, "credit": credit})
                        row_cc2 += 1

                if account == cc3 and (not cc3s or special == cc3s) and (not cc3c or control == cc3c):
                    if credit != 0:
                        added_c = True
                        columns.append({"row": row_cc3, "column": "cc3", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": 0, "credit": credit})
                        row_cc3 += 1

                if not added_d and not added_c:
                    if debit != 0 or credit != 0:
                        sundries_col.append({"row": row_cs, "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit,"credit": credit})
                        row_cs += 1
                elif not added_d and added_c:
                    if debit != 0:
                        sundries_col.append({"row": row_cs, "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit,"credit": 0})
                        row_cs += 1
                elif added_d and not added_c:
                    if credit != 0:
                        sundries_col.append({"row": row_cs, "account": account,"special": special,"bank": bank,"tax": tax,"debit": 0,"credit": credit})
                        row_cs += 1

            if remittance_type == "dep":
                added_d = False
                added_c = False
                if account == dd1 and (not dd1s or special == dd1s) and (not dd1c or control == dd1c):
                    if debit != 0:
                        added_d = True
                        columns.append({"row": row_dd1, "column": "dd1", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": debit, "credit": 0})
                        row_dd1 += 1

                if account == dc1 and (not dc1s or special == dc1s) and (not dc1c or control == dc1c):
                    if credit != 0:
                        added_c = True
                        columns.append({"row": row_dc1, "column": "dc1", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": 0, "credit": credit})
                        row_dc1 += 1

                if not added_d and not added_c:
                    if debit != 0 or credit != 0:
                        sundries_dep.append({"row": row_ds, "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit,"credit": credit})
                        row_ds += 1
                elif not added_d and added_c:
                    if debit != 0:
                        sundries_dep.append({"row": row_ds, "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit,"credit": 0})
                        row_ds += 1
                elif added_d and not added_c:
                    if credit != 0:
                        sundries_dep.append({"row": row_ds, "account": account,"special": special,"bank": bank,"tax": tax,"debit": 0,"credit": credit})
                        row_dc1 += 1

        max_rows = max(
                    row_cd1 - 1,
                    row_cc1 - 1,
                    row_cc2 - 1,
                    row_cc3 - 1,
                    row_cs - 1,
                    row_dd1 - 1,
                    row_dc1 - 1,
                    row_ds - 1
                )
        
        return columns,sundries_col,sundries_dep,max_rows
    
    for j in journals:
        try:
            remittances = j.entries.filter(entry_remittance_type__in=["col","dep"]).order_by("entry_remittance_number")
            if not remittances:
                en = {
                    "jToken": str(j.token),
                    "date": j.journal_date,
                    "jev": j.journal_jev,
                    "remittance": "",
                    "name": "",
                    "cd1": 0, "cc1": 0, "cc2": 0, "cc3": 0,
                    "ca": "", "cp": "", "ca_l": "", "cp_l": "",
                    "csd": 0, "csc": 0,
                    "dd1": 0,
                    "dsd": 0,
                    "dsc": 0,
                    "dc1": 0,
                }
                journal_rows.append(en)
                continue
            for r in remittances:
                if detailed:
                    rows = entity.entries.filter(entry_remittance=r)
                else:
                    rows = JournalEntry(request,entity).process(r,True)
                
                remittance_type = r.entry_remittance_type

                columns,sundries_col,sundries_dep,max_rows = getAmount(rows,remittance_type)
                if not rows:
                    en = {
                        "jToken": str(j.token),
                        "date": j.journal_date,
                        "jev": j.journal_jev,
                        "remittance": r.entry_remittance_number,
                        "name": r.entry_remittance_name,
                        "cd1": 0, "cc1": 0, "cc2": 0, "cc3": 0,
                        "ca": "", "cp": "", "ca_l": "", "cp_l": "",
                        "csd": 0, "csc": 0,
                        "dd1": 0,
                        "dsd": 0,
                        "dsc": 0,
                        "dc1": 0,
                    }
                    journal_rows.append(en)
                    continue

                for row in range(1, max_rows + 1):
                    if row == 1:
                        en = {"jToken": str(j.token), "date": j.journal_date,"jev": j.journal_jev,"remittance": r.entry_remittance_number,"name": r.entry_remittance_name,
                            "cd1": 0, "cc1": 0, "cc2": 0, "cc3": 0,
                            "ca": "", "cp": "", "ca_l": "", "cp_l": "", "b_1": "", "t_1": "",
                            "csd": 0, "csc": 0,
                            "dd1": 0, "dsd": 0, "dsc": 0, "dc1": 0,
                        }
                    else:
                        en = {"jToken": str(j.token), "date": "","jev": "","remittance": "","name": "",
                            "cd1": 0, "cc1": 0, "cc2": 0, "cc3": 0,
                            "ca": "", "cp": "", "ca_l": "", "cp_l": "", "cb_1": "", "ct_1": "",
                            "csd": 0, "csc": 0,
                            "da": "", "dp": "", "da_1": "", "dp_1": "", "dp_1": "", "dt_1": "",
                            "dd1": 0, "dsd": 0, "dsc": 0, "dc1": 0,
                        }

                    for s in columns:
                        if s["row"] == row:
                            en[s["column"]] = s["debit"] or s["credit"]

                    for s in sundries_col:
                        if s["row"] == row:
                            en["ca"] = s["account"]
                            en["cp"] = s["special"]
                            en["ca_l"] = fetchObject(s["account"],entity.accounts,"account_code")
                            en["cp_l"] = fetchObject(s["special"],entity.specials,"special_code")
                            en["cb_l"] = fetchObject(s["bank"],entity.banks,"bank_code")
                            en["ct_l"] = fetchObject(s["tax"],entity.taxes,"tax_code")
                            en["csd"] = s["debit"]
                            en["csc"] = s["credit"]
                    
                    for s in sundries_dep:
                        if s["row"] == row:
                            en["da"] = s["account"]
                            en["dp"] = s["special"]
                            en["da_l"] = fetchObject(s["account"],entity.accounts,"account_code")
                            en["dp_l"] = fetchObject(s["special"],entity.specials,"special_code")
                            en["db_l"] = fetchObject(s["bank"],entity.banks,"bank_code")
                            en["dt_l"] = fetchObject(s["tax"],entity.taxes,"tax_code")
                            en["dsd"] = s["debit"]
                            en["dsc"] = s["credit"]

                    for key in total:
                        total[key] += en[key]
                    journal_rows.append(en)
        except Exception:
            pass

    recap_rows = getRecap(entity,recap)

    return journal_rows,recap_rows,head,total

def getJournalsCash(request,entity,journals,type,detailed=False):
    journal_rows = []
    recap_rows = []
    main,sub = getMain(request,entity)

    match type:
        case "cash":
            c1 = main["cdj_c1"]
            c2 = main["cdj_c2"]
            d1 = main["cdj_d1"]
            d2 = main["cdj_d2"]
            d3 = main["cdj_d3"]
            d4 = main["cdj_d4"]
            c1s = main["cdj_c1_s"]
            c2s = main["cdj_c2_s"]
            d1s = main["cdj_d1_s"]
            d2s = main["cdj_d2_s"]
            d3s = main["cdj_d3_s"]
            d4s = main["cdj_d4_s"]
            c1b = main["cdj_c1_b"]
            c2b = main["cdj_c2_b"]
            d1b = main["cdj_d1_b"]
            d2b = main["cdj_d2_b"]
            d3b = main["cdj_d3_b"]
            d4b = main["cdj_d4_b"]
        case "liquidation":
            c1 = main["lj_c1"]
            c2 = main["lj_c2"]
            d1 = main["lj_d1"]
            d2 = main["lj_d2"]
            d3 = main["lj_d3"]
            d4 = main["lj_d4"]
            c1s = main["lj_c1_s"]
            c2s = main["lj_c2_s"]
            d1s = main["lj_d1_s"]
            d2s = main["lj_d2_s"]
            d3s = main["lj_d3_s"]
            d4s = main["lj_d4_s"]
            c1b = main["lj_c1_b"]
            c2b = main["lj_c2_b"]
            d1b = main["lj_d1_b"]
            d2b = main["lj_d2_b"]
            d3b = main["lj_d3_b"]
            d4b = main["lj_d4_b"]
        case "general" | "beginning":
            c1 = ""
            c2 = ""
            d1 = ""
            d2 = ""
            d3 = ""
            d4 = ""
            c1s = ""
            c2s = ""
            d1s = ""
            d2s = ""
            d3s = ""
            d4s = ""
            c1b = ""
            c2b = ""
            d1b = ""
            d2b = ""
            d3b = ""
            d4b = ""
        case _:
            c1 = main["ckdj_c1"]
            c2 = main["ckdj_c2"]
            d1 = main["ckdj_d1"]
            d2 = main["ckdj_d2"]
            d3 = main["ckdj_d3"]
            d4 = main["ckdj_d4"]
            c1s = main["ckdj_c1_s"]
            c2s = main["ckdj_c2_s"]
            d1s = main["ckdj_d1_s"]
            d2s = main["ckdj_d2_s"]
            d3s = main["ckdj_d3_s"]
            d4s = main["ckdj_d4_s"]
            c1b = main["ckdj_c1_b"]
            c2b = main["ckdj_c2_b"]
            d1b = main["ckdj_d1_b"]
            d2b = main["ckdj_d2_b"]
            d3b = main["ckdj_d3_b"]
            d4b = main["ckdj_d4_b"]

    head = {
        "c1": fetchObject(c1,entity.accounts),
        "c2": fetchObject(c2,entity.accounts),
        "d1": fetchObject(d1,entity.accounts),
        "d2": fetchObject(d2,entity.accounts),
        "d3": fetchObject(d3,entity.accounts),
        "d4": fetchObject(d4,entity.accounts),
        "c1s": fetchObject(c1s,entity.specials),
        "c2s": fetchObject(c2s,entity.specials),
        "d1s": fetchObject(d1s,entity.specials),
        "d2s": fetchObject(d2s,entity.specials),
        "d3s": fetchObject(d3s,entity.specials),
        "d4s": fetchObject(d4s,entity.specials),
        "c1b": fetchObject(c1b,entity),
        "c2b": fetchObject(c2b,entity),
        "d1b": fetchObject(d1b,entity),
        "d2b": fetchObject(d2b,entity),
        "d3b": fetchObject(d3b,entity),
        "d4b": fetchObject(d4b,entity),
    }

    total = {
        "c1": 0, "c2": 0,
        "d1": 0, "d2": 0, "d3": 0, "d4": 0,
        "sd": 0, "sc": 0,
    }

    recap = defaultdict(lambda: {
        "account": "",
        "special": "",
        "control": "",
        "a_l": "",
        "a_lc": "",
        "p_l": "",
        "p_lc": "",
        "c_l": "",
        "c_lc": "",
        "debit": 0,
        "credit": 0,
    })
    
    c1c = str(x) if (x := fetchObject(c1b, entity, "token")) is not None else None
    c2c = str(x) if (x := fetchObject(c2b, entity, "token")) is not None else None
    d1c = str(x) if (x := fetchObject(d1b, entity, "token")) is not None else None
    d2c = str(x) if (x := fetchObject(d2b, entity, "token")) is not None else None
    d3c = str(x) if (x := fetchObject(d3b, entity, "token")) is not None else None
    d4c = str(x) if (x := fetchObject(d4b, entity, "token")) is not None else None

    if "bank" == fetchObject(c1,entity.accounts,"account_type"):
        c1c = str(fetchObject(type,entity,"token")) if not c1b else str(fetchObject(c1b,entity,"token"))

    if "bank" == fetchObject(c2,entity.accounts,"account_type"):
        c2c = str(fetchObject(type,entity,"token")) if not c2b else str(fetchObject(c2b,entity,"token"))
        
    if "bank" == fetchObject(d1,entity.accounts,"account_type"):
        d1c = str(fetchObject(type,entity,"token")) if not d1b else str(fetchObject(d1b,entity,"token"))

    if "bank" == fetchObject(d2,entity.accounts,"account_type"):
        d2c = str(fetchObject(type,entity,"token")) if not d2b else str(fetchObject(d2b,entity,"token"))

    if "bank" == fetchObject(d3,entity.accounts,"account_type"):
        d3c = str(fetchObject(type,entity,"token")) if not d3b else str(fetchObject(d3b,entity,"token"))

    if "bank" == fetchObject(d4,entity.accounts,"account_type"):
        d4c = str(fetchObject(type,entity,"token")) if not d4b else str(fetchObject(d4b,entity,"token"))

    def getAmount(rows):
        columns = []
        sundries = []
        row_c1 = 1
        row_c2 = 1
        row_d1 = 1
        row_d2 = 1
        row_d3 = 1
        row_d4 = 1
        row_s = 1
        for re in rows:
            if detailed:
                r = re
            else:
                r = re.entry
            account = str(r.entry_account_id)
            special = str(r.entry_special_id)
            if r.entry_account.account_type == "bank":
                bank = str(r.entry_bank_id)
                tax = ""
                control = str(r.entry_bank_id)
                cc = fetchObject(control, entity.banks)
            elif r.entry_account.account_type == "tax":
                bank = ""
                tax = str(r.entry_tax_id)
                control = str(r.entry_tax_id)
                cc = fetchObject(control, entity.taxes)
            else:
                bank = ""
                tax = ""
                control = str(None)
                cc = ""

            if detailed:
                debit = r.entry_amount_debit or 0
                credit = r.entry_amount_credit or 0 
            else:
                debit = re.debit or 0
                credit = re.credit or 0 

            key = (account, control, special)
            ac = fetchObject(account, entity.accounts)
            sc = fetchObject(special, entity.specials)
            
            control_name = ""
            control_code = ""
            if ac:
                if ac.account_type == "bank":
                    control_name = cc.bank_name if cc else ""
                    control_code = cc.bank_code if cc else ""
                elif ac.account_type == "tax":
                    control_name = cc.tax_name if cc else ""
                    control_code = cc.tax_code if cc else ""
                    
            if "entries" not in recap[key]:
                recap[key]["entries"] = []
            if re.subsidiary:
                for sub in re.subsidiary:
                    recap[key]["entries"].append(str(sub.entry.token))

            recap[key]["account"] = account
            recap[key]["special"] = special
            recap[key]["control"] = control
            recap[key]["a_l"] = ac.account_name if ac else ""
            recap[key]["a_lc"] = ac.account_code if ac else ""
            recap[key]["p_l"] = sc.special_name if sc else ""
            recap[key]["p_lc"] = sc.special_code if sc else ""
            recap[key]["c_l"] = control_name
            recap[key]["c_lc"] = control_code
            recap[key]["debit"] += debit
            recap[key]["credit"] += credit

            added_d = False
            added_c = False
            if account == c1 and (not c1s or special == c1s) and (not c1c or control == c1c):
                if credit !=0:
                    added_c = True
                    columns.append({"row": row_c1, "column": "c1", "account": account,"control": control,"special": special,"bank": bank,"tax": tax,"debit": 0, "credit": credit})
                    row_c1 += 1

            if account == c2 and (not c2s or special == c2s) and (not c2c or control == c2c):
                if credit !=0:
                    added_c = True
                    columns.append({"row": row_c2, "column": "c2", "account": account,"special": special,"bank": bank,"tax": tax,"debit": 0, "credit": credit})
                    row_c2 += 1
                    
            if account == d1 and (not d1s or special == d1s) and (not d1c or control == d1c):
                if debit != 0:
                    added_d = True
                    columns.append({"row": row_d1, "column": "d1", "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit, "credit": 0})
                    row_d1 += 1
                    
            if account == d2 and (not d2s or special == d2s) and (not d2c or control == d2c):
                if debit != 0:
                    added_d = True
                    columns.append({"row": row_d2, "column": "d2", "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit, "credit": 0})
                    row_d2 += 1
                    
            if account == d3 and (not d3s or special == d3s) and (not d3c or control == d3c):
                if debit != 0:
                    added_d = True
                    columns.append({"row": row_d3, "column": "d3", "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit, "credit": 0})
                    row_d3 += 1
                    
            if account == d4 and (not d4s or special == d4s) and (not d4c or control == d4c):
                if debit != 0:
                    added_d = True
                    columns.append({"row": row_d4, "column": "d4", "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit, "credit": 0})
                    row_d4 += 1

            if not added_d and not added_c:
                if debit != 0 or credit != 0:
                    sundries.append({"row": row_s, "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit,"credit": credit})
                    row_s += 1
            elif not added_d and added_c:
                if debit != 0:
                    sundries.append({"row": row_s, "account": account,"special": special,"bank": bank,"tax": tax,"debit": debit,"credit": 0})
                    row_s += 1
            elif added_d and not added_c:
                if credit != 0:
                    sundries.append({"row": row_s, "account": account,"special": special,"bank": bank,"tax": tax,"debit": 0,"credit": credit})
                    row_s += 1

        max_rows = max(
            row_c1 - 1,
            row_c2 - 1,
            row_d1 - 1,
            row_d2 - 1,
            row_d3 - 1,
            row_d4 - 1,
            row_s - 1
        )
        
        return columns,sundries,max_rows

    for j in journals:
        try:
            if detailed:
                rows = j.entries.all()
            else:
                rows = JournalEntry(request,entity).process(j)
            columns, sundries, max_rows = getAmount(rows)
            
            if not rows:
                en = {
                    "jToken": str(j.token),
                    "date": j.journal_date,
                    "check": j.journal_check,
                    "jev": j.journal_jev,
                    "obr": j.journal_obr,
                    "payee": j.journal_name,
                    "particulars": j.journal_particulars,
                    "c1": 0, "c2": 0, "d1": 0, "d2": 0, "d3": 0, "d4": 0,
                    "a": "", "p": "", "a_l": "", "p_l": "",
                    "sd": 0, "sc": 0,
                }
                journal_rows.append(en)
                continue

            for row in range(1, max_rows + 1):
                if row == 1:
                    en = {"jToken": str(j.token), "date": j.journal_date,"check": j.journal_check,"jev": j.journal_jev,"obr": j.journal_obr,"payee": j.journal_name,"particulars": j.journal_particulars,
                        "c1": 0, "c2": 0, "d1": 0, "d2": 0, "d3": 0, "d4": 0, "a": "", "p": "", "a_l": "", "b_l": "", "t_l": "", "p_l": "", "sd": 0, "sc": 0,
                    }
                else:
                    en = {"jToken": str(j.token), "date": "", "check": "", "jev": "", "obr": "","payee": "", "particulars": "",
                        "c1": 0, "c2": 0, "d1": 0, "d2": 0, "d3": 0, "d4": 0, "a": "", "p": "", "a_l": "", "b_l": "", "t_l": "", "p_l": "", "sd": 0, "sc": 0
                    }
                
                for s in columns:
                    if s["row"] == row:
                        en[s["column"]] = s["debit"] or s["credit"]

                for s in sundries:
                    if s["row"] == row:
                        en["a"] = s["account"]
                        en["p"] = s["special"]
                        en["a_l"] = fetchObject(s["account"],entity.accounts,"account_code")
                        en["p_l"] = fetchObject(s["special"],entity.specials,"special_code")
                        en["b_l"] = fetchObject(s["bank"],entity.banks,"bank_code")
                        en["t_l"] = fetchObject(s["tax"],entity.taxes,"tax_code")
                        en["sd"] = s["debit"]
                        en["sc"] = s["credit"]

                for key in total:
                    total[key] += en[key]
                journal_rows.append(en)
        except Exception:
            pass

    recap_rows = getRecap(entity,recap)
    
    return journal_rows,recap_rows,head,total

def getRecap(entity,recap):
    recap_grouped = {}
    r_d = r_c = 0

    for row in recap.values():
        try:
            entries = row["entries"]
            special = row["special"]
            account = row["account"]

            def getSubRecap():
                e = []
                for token in entries:
                    entry = fetchObject(token,entity.entries)
                    if entry:
                        e.append(entry)
                return e
        
            if special not in recap_grouped:
                recap_grouped[special] = {
                    "special": special,
                    "p_l": row["p_l"],
                    "p_lc": row["p_lc"],
                    "debit": 0,
                    "credit": 0,
                    "accounts": [],
                }
            
            name = row["a_l"]
            code = row["a_lc"]
            control = row["control"]
            control_name = row["c_l"]
            control_code = row["c_lc"]
            if control_code or control_name:
                account_name = f"{name} - {control_code} {control_name}"
            else:
                account_name = name
            account_type = fetchObject(account,entity.accounts,"account_type")
            account_nominal = fetchObject(account,entity.accounts,"account_nominal")
            recap_grouped[special]["accounts"].append({
                "account": account,
                "control": control,
                "a_l": account_name,
                "a_lc": code,
                "c_l": control_name,
                "c_lc": control_code,
                "debit": row["debit"],
                "credit": row["credit"],
                "recap_controls": getSubRecap() if (account_type == "subsidiary" and account_nominal == "permanent") else [],
            })

            recap_grouped[special]["debit"] += row["debit"]
            recap_grouped[special]["credit"] += row["credit"]
            r_d += row["debit"]
            r_c += row["credit"]
        except Exception:
            pass

    recap_rows = sorted(
        recap_grouped.values(),
        key=lambda x: x["p_lc"] or ""
    )

    for special in recap_rows:
        special["accounts"].sort(
            key=lambda x: (
                x["a_lc"] or "",
                x["c_lc"] or ""
            )
        )

    recap_rows.append({
        "special": "total",
        "debit": r_d,
        "credit": r_c,
    })
    return recap_rows


def get_cashflow(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js):
    cashflow_map = {str(a.token): a for a in entity.cashflows.all()}

    previous_2,previous_1,previous,current,prev,curr,_=get_entries_4(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js)

    current_cashflow = get_entries_cashflow(current,cashflow_map)
    previous_cashflow = get_entries_cashflow(previous,cashflow_map)

    def process_2(current_list,previous_list):
        out = []
        cashflow_groups = {
            cls: {
                "inflow": [],
                "outflow": [],
            }
            for cls in ["operating", "investing", "financing"]
        }

        for cf in cashflow_map.values():
            if cf.cashflow_class in cashflow_groups and cf.cashflow_class_sub in ["inflow", "outflow"]:
                cashflow_groups[cf.cashflow_class][cf.cashflow_class_sub].append(cf)

        current_map = {str(c["cashflow"].token): c["amount"] for c in current_list if c["cashflow"]}
        previous_map = {str(c["cashflow"].token): c["amount"] for c in previous_list if c["cashflow"]}

        current_special = {c["id"]: c["amount"] for c in current_list if not c["cashflow"]}
        previous_special = {c["id"]: c["amount"] for c in previous_list if not c["cashflow"]}

        nct = current_special.get("noncashflow", Decimal("0.00"))
        npt = previous_special.get("noncashflow", Decimal("0.00"))
        uccft = current_special.get("undetermined", Decimal("0.00"))
        upcft = previous_special.get("undetermined", Decimal("0.00"))

        for groups in cashflow_groups.values():
            for flow in ["inflow", "outflow"]:
                for cf in groups[flow]:
                    token = str(cf.token)
                    cf.current = current_map.get(token, Decimal("0.00"))
                    cf.prior = previous_map.get(token, Decimal("0.00"))

        for cls,label in [("operating","Operating"),("investing","Investing"),("financing","Financing")]:
            ins = cashflow_groups[cls]["inflow"]
            outs = cashflow_groups[cls]["outflow"]

            it = sum((cf.current for cf in ins), Decimal("0.00"))
            ip = sum((cf.prior for cf in ins), Decimal("0.00"))
            ot = sum((cf.current for cf in outs), Decimal("0.00"))
            op = sum((cf.prior for cf in outs), Decimal("0.00"))

            out.append({
                "label": f"Cash from {label} Activities",
                "inflows_label": "Cash Inflows",
                "inflows": ins,
                "inflows_total": it,
                "inflows_total_prior": ip,
                "inflows_total_label": "Total Cash Inflows",
                "outflows_label": "Cash Outflows",
                "outflows": outs,
                "outflows_total": ot,
                "outflows_total_prior": op,
                "outflows_total_label": "Total Cash Outflows",
                "total": it - ot,
                "total_prior": ip - op,
                "total_label": f"Total Cash from {label} Activities",
                "ntotal": 0,
                "ntotal_prior": 0,
                "und": 0,
                "und_prior": 0,
                "cashflow": "cashflow"
            })

        out.append({
            "total":0,"total_prior":0,
            "ntotal": nct,"ntotal_prior": npt,
            "und": 0,"und_prior": 0,
            "cashflow": "noncashflow"
        })
        
        out.append({
            "total":0,"total_prior":0,
            "ntotal": 0,"ntotal_prior": 0,
            "und": uccft,"und_prior": upcft,
            "cashflow": "noncashflow"
        })

        return out

    current_list = process_cashflow(current_cashflow,cashflow_map)
    previous_list = process_cashflow(previous_cashflow,cashflow_map)
    cashflows = process_2(current_list,previous_list)

    def cash(entries):
        return entries.filter(entry_account__account_type__in=["cash","petty","bank"]).aggregate(
            total=Sum(
                Coalesce(F("entry_amount_debit"), Value(0),output_field=DecimalField(max_digits=50, decimal_places=2)) - 
                Coalesce(F("entry_amount_credit"), Value(0),output_field=DecimalField(max_digits=50, decimal_places=2))
            ))["total"] or Decimal("0")

    cb=cash(previous_1)
    cbp=cash(previous_2)
    
    
    ct=sum(i["total"] for i in cashflows)
    pt=sum(i["total_prior"] for i in cashflows)
    
    nct=sum(i["ntotal"] for i in cashflows)
    npt=sum(i["ntotal_prior"] for i in cashflows)

    uccf=sum(i["und"] for i in cashflows)
    upcf=sum(i["und_prior"] for i in cashflows)

    return {
        "current":cashflows,
        "cash_beginning":cb,
        "cash_beginning_prior":cbp,
        "current_noncashflow":nct,
        "previous_noncashflow":npt,
        "current_undetermined":uccf,
        "previous_undetermined":upcf,
        "current_total":ct,
        "previous_total":pt,
        "current_end":cb+ct,
        "previous_end":cbp+pt,
        "prev_period": prev.strftime("%B %d, %Y") if prev else "",
        "cur_period": curr.strftime("%B %d, %Y") if curr else "",
    } 

def process_cashflow(totals,cashflow_map):
    cashflow_list = {}
    for t in totals:
        cashflow_id = t["effective_cashflow_id"]
        if cashflow_id in ["noncashflow", "undetermined"]:
            amount = t["credit"] - t["debit"]
        else:
            cashflow = cashflow_map.get(cashflow_id)
            if not cashflow: 
                continue

            flow = cashflow.cashflow_class_sub

            amount = (t["credit"] - t["debit"]) if flow == "inflow" else (t["debit"] - t["credit"])

        if cashflow_id not in cashflow_list:
            cashflow_list[cashflow_id] = {
                "cashflow": cashflow_map.get(cashflow_id),
                "amount": Decimal("0.00") 
            }

        cashflow_list[cashflow_id]["amount"] += amount


    cashflow_list = [
        {"cashflow": v["cashflow"], "amount": v["amount"], "id": k}
        for k, v in cashflow_list.items()
    ]

    return cashflow_list
    
def get_entries_cashflow(entries,cashflow_map):
    cash_types = ["cash","petty","bank"]
    entries = entries.exclude(entry_account__account_type__in=cash_types)
    journal_entries = entries.model.objects.filter(entry_journal_id=OuterRef("entry_journal_id")).exclude(entry_account__account_type__in=cash_types)
    
    effective_cashflow = Case(
        When(entry_cashflow_id__in=cashflow_map.keys(), then=F("entry_cashflow_id")),
        When(entry_account__account_cashflow_id__in=cashflow_map.keys(), then=F("entry_account__account_cashflow_id")),
        default=Value(None),
        output_field=CharField()
    )

    valid_cashflows = (
        journal_entries
        .annotate(cf=effective_cashflow)
        .exclude(cf__isnull=True)
        .values("entry_journal_id")
        .annotate(total=Count("cf", distinct=True))
        .values("total")[:1]
    )


    single_cashflow = (
        journal_entries
        .annotate(cf=effective_cashflow)
        .exclude(cf__isnull=True)
        .values("cf")
        .distinct()
        .values("cf")[:1]
    )

    entry_list = (
        entries
        .annotate(
            journal_cf_count=Subquery(valid_cashflows),
            journal_single_cf=Subquery(single_cashflow),
            effective_cashflow_id=Case(
                When(entry_journal__journal_cashflow__in=cashflow_map.keys(),then=F("entry_journal__journal_cashflow")),
                When(~Q(entry_journal__journal_cashflow="true"),then=Value("noncashflow")),
                When(entry_cashflow_id__in=cashflow_map.keys(),then=F("entry_cashflow_id")),
                When(entry_account__account_cashflow_id__in=cashflow_map.keys(),then=F("entry_account__account_cashflow_id")),
                When(journal_cf_count=1,then=F("journal_single_cf")),
                default=Value("undetermined"),
                output_field=CharField()
            )
        )
        .exclude(effective_cashflow_id__isnull=True)
        .values("entry_journal_id", "effective_cashflow_id")
        .annotate(
            debit=Coalesce(Sum("entry_amount_debit"),Value(Decimal("0.00")),output_field=DecimalField(max_digits=50, decimal_places=2)),
            credit=Coalesce(Sum("entry_amount_credit"),Value(Decimal("0.00")),output_field=DecimalField(max_digits=50, decimal_places=2))
        )
    )

    entry_list = [
        {
            **row,
            "entry_journal_id": str(row["entry_journal_id"]),
            "effective_cashflow_id": (
                str(uuid.UUID(row["effective_cashflow_id"]))
                if row["effective_cashflow_id"] not in ["noncashflow", "undetermined"]
                else row["effective_cashflow_id"]
            ),
        }
        for row in entry_list
    ]
    
    return entry_list
    
def cashflow_entry_helper(entity, entries):
    cash_types = ["cash", "bank", "petty"]
    entries = entries.filter(entry_journal=OuterRef("pk"))
    cash = entries.filter(entry_account__account_type__in=cash_types)
    noncash = entries.exclude(entry_account__account_type__in=cash_types)

    has_cash = Exists(cash)
    has_noncash = Exists(noncash)

    assigned_cashflows = (noncash
        .filter(Q(entry_cashflow__isnull=False) | Q(entry_account__account_cashflow__isnull=False))
        .values("entry_journal")
        .annotate(
            total=Count(Coalesce("entry_cashflow_id", "entry_account__account_cashflow_id"), distinct=True),
            cashflow_id=Min(Coalesce("entry_cashflow_id", "entry_account__account_cashflow_id")),
        )
    )

    journals = entity.journals.annotate(
        has_cash=has_cash,
        has_noncash=has_noncash,
        cashflow_count=Coalesce(Subquery(assigned_cashflows.values("total")[:1]), Value(0), output_field=IntegerField()),
        single_cashflow_id=Subquery(assigned_cashflows.filter(total=1).values("cashflow_id")[:1]),
    ).filter(has_cash=True, has_noncash=True)

    undetermined = noncash.filter(entry_cashflow__isnull=True,entry_account__account_cashflow__isnull=True,)

    undetermined_cashflow = (undetermined.values("entry_journal")
        .annotate(total=Sum(F("entry_amount_debit") + F("entry_amount_credit")))
        .values("total")[:1]
    )

    cash_amount = (cash.values("entry_journal")
        .annotate(total=Sum(F("entry_amount_debit") - F("entry_amount_credit")))
        .values("total")[:1]
    )

    journals = journals.annotate(
        undetermined_cashflow=Case(
            When(cashflow_count=1, then=Value(0)),
            default=Coalesce(Subquery(undetermined_cashflow, output_field=DecimalField()), Value(0)),
            output_field=DecimalField(),
        ),
        undetermined_cash=Case(
            When(cashflow_count=0, then=Coalesce(Subquery(cash_amount, output_field=DecimalField()), Value(0))),
            default=Value(0),
            output_field=DecimalField(),
        ),
    )

    return cash, noncash, journals

def cashflow_journal_helper(entity,entries,cashflow):
    cashflow_map = {str(a.token): a for a in entity.cashflows.all()}
    entry_lists = get_entries_cashflow(entries,cashflow_map)

    if cashflow == "noncashflow":
        selected = [row for row in entry_lists if row["effective_cashflow_id"] == "noncashflow"]
        journal_amounts = {
            row["entry_journal_id"]: row["credit"] - row["debit"]
            for row in selected
        }
    elif cashflow == "undetermined_cashflow":
        selected = [row for row in entry_lists if row["effective_cashflow_id"] == "undetermined"]
        journal_amounts = {
            row["entry_journal_id"]: row["credit"] - row["debit"]
            for row in selected
        }
    else:
        selected = [row for row in entry_lists if row["effective_cashflow_id"] == str(cashflow.token)]
        is_inflow = cashflow_map[str(cashflow.token)].cashflow_class_sub == "inflow"

        journal_amounts = {
            row["entry_journal_id"]: (
                row["credit"] - row["debit"] if is_inflow
                else row["debit"] - row["credit"]
            )
            for row in selected
        }

    journals = entity.journals.filter(token__in=journal_amounts).annotate(
        amount=Case(
            *[
                When(token=token, then=Value(amount))
                for token, amount in journal_amounts.items()
            ],
            default=Value(0),
            output_field=DecimalField(max_digits=50, decimal_places=2)
        ),
        cashflow_name=Case(
            When(journal_cashflow="true", then=Value("Multiple Cash Flows")),
            *[
                When(journal_cashflow=token, then=Value(cf.cashflow_name))
                for token, cf in cashflow_map.items()
            ],
            default=Value("Non Cash Flow Transaction"),
            output_field=CharField()
        )
    )
    
    total_amount = sum(journal_amounts.values(), Decimal("0.00"))
    return total_amount, journals

def pp(printed):
    import pprint
    pprint.pprint(printed)

def get_performance(request,entity,form_js,period_js,cutoff_js,fund_js,special_js,zero_js,unapproved_js,closing_js):
    form_list = formHelper(request,entity,form_js,"performance")
    suspense_groups = []
    form_mapping = form_list_mapping(form_list)

    group_map = {str(a.token): a for a in entity.groups.filter(group_class__in=["pl","oci"])}
    previous_2,previous_1,previous,current,prev,curr,_ = get_entries_4(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js)

    performance = get_entries_performance(entity, previous, current, group_map, form_list)
    
    for token, group in performance.items():
        node = form_mapping.get(token)
        if node:
            item = node["item"]
            item.previous = group.previous
            item.current = group.current
        else:
            suspense_groups.append(group)

    process_form_performance(form_list)
    process_form_summations(form_list)
    
    return {
        "form_list": form_list,
        "suspense_groups": suspense_groups,
        "prev_period": prev.strftime("%B %d, %Y") if prev else "",
        "cur_period": curr.strftime("%B %d, %Y") if curr else "",
    }

def process_form_performance(nodes):
    always_expand = {
        "asset", "asset_current", "asset_noncurrent",
        "liability", "liability_current", "liability_noncurrent",
        "equity", "income", "expense",
    }

    for node in nodes:
        item = node["item"]
        children = node["children"]

        item.previous = getattr(item, "previous", Decimal("0.00")) or Decimal("0.00")
        item.current = getattr(item, "current", Decimal("0.00")) or Decimal("0.00")

        process_form_performance(children)

        is_structural = (
            item.form_type == "main" or
            item.form_category in always_expand
        )

        if not is_structural and not item.form_expand:
            item.previous += sum(
                (child["item"].previous_sum for child in children),
                Decimal("0.00")
            )
            item.current += sum(
                (child["item"].current_sum for child in children),
                Decimal("0.00")
            )
            node["children"] = []

        item.previous_sum = item.previous
        item.current_sum = item.current

        if node["children"]:
            item.previous_sum += sum(
                (child["item"].previous_sum for child in node["children"]),
                Decimal("0.00")
            )
            item.current_sum += sum(
                (child["item"].current_sum for child in node["children"]),
                Decimal("0.00")
            )

def process_form_summations(nodes):
    previous_sum = Decimal("0.00")
    current_sum = Decimal("0.00")
    sub_previous_sum = Decimal("0.00")
    sub_current_sum = Decimal("0.00")

    for node in nodes:
        item = node["item"]
        process_form_summations(node["children"])

        if item.form_category == "summation":
            item.previous = previous_sum
            item.current = current_sum
            item.previous_sum = previous_sum
            item.current_sum = current_sum
            sub_previous_sum = Decimal("0.00")
            sub_current_sum = Decimal("0.00")

        elif item.form_category == "sub_summation":
            item.previous = sub_previous_sum
            item.current = sub_current_sum
            item.previous_sum = sub_previous_sum
            item.current_sum = sub_current_sum

            sub_previous_sum = Decimal("0.00")
            sub_current_sum = Decimal("0.00")

        else:
            item.previous_sum = item.previous + sum(
                (child["item"].previous_sum for child in node["children"]
                if child["item"].form_category not in ["summation", "sub_summation"]),
                Decimal("0.00")
            )
            item.current_sum = item.current + sum(
                (child["item"].current_sum for child in node["children"]
                if child["item"].form_category not in ["summation", "sub_summation"]),
                Decimal("0.00")
            )

            previous_sum += item.previous_sum
            current_sum += item.current_sum
            sub_previous_sum += item.previous_sum
            sub_current_sum += item.current_sum


def form_list_mapping(form_list):
    mapping = {}

    def traverse(nodes):
        for node in nodes:
            item = node["item"]

            if item.form_group_id:
                mapping[str(item.form_group_id)] = node

            traverse(node["children"])

    traverse(form_list)
    return mapping

def get_entries_performance(entity, previous, current, group_map, form_list):
    performance = {}
    account_map = {}

    def collect_accounts(nodes):
        for node in nodes:
            account = node["item"]
            account.previous = Decimal("0.00")
            account.current = Decimal("0.00")
            account_map[str(account.pk)] = account

            collect_accounts(node["accounts"])

    def collect_forms(nodes):
        for node in nodes:
            collect_accounts(node["accounts"])
            collect_forms(node["children"])

    collect_forms(form_list)

    for entries, field in [(previous, "previous"), (current, "current")]:
        totals = (
            entries
            .filter(entry_account__account_group_id__in=group_map.keys())
            .values(
                "entry_account_id",
                "entry_account__account_group_id",
                "entry_account__account_balance"
            )
            .annotate(
                debit=Coalesce(
                    Sum("entry_amount_debit"),
                    Value(Decimal("0.00")),
                    output_field=DecimalField(max_digits=50, decimal_places=2)
                ),
                credit=Coalesce(
                    Sum("entry_amount_credit"),
                    Value(Decimal("0.00")),
                    output_field=DecimalField(max_digits=50, decimal_places=2)
                )
            )
        )

        for t in totals:
            group_id = str(t["entry_account__account_group_id"])
            account_id = str(t["entry_account_id"])
            amount = t["credit"] - t["debit"]

            group_data = performance.setdefault(group_id, {
                "previous": Decimal("0.00"),
                "current": Decimal("0.00"),
            })

            group_data[field] += amount

            account = account_map.get(account_id)
            if account:
                setattr(account, field, getattr(account, field) + amount)

    for token, group in group_map.items():
        data = performance.get(token, {})
        group.previous = data.get("previous", Decimal("0.00"))
        group.current = data.get("current", Decimal("0.00"))

    return group_map

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_view", mode="json")
def report_journal_view(request,report):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    report_js = report
    if not report_js in ["position","performance","equity","notes","cashflow","tb"]:
        return redirect(reverse("dashboard"))
    info = None
    cashflow = None
    account = None
    control = None
    if report_js == "cashflow":
        cashflow_js = request.GET.get("cashflow")
        if cashflow_js == "noncashflow":
            cashflow = cashflow_js
            info = "Non Cash Flow"
        elif cashflow_js == "undetermined_cashflow":
            cashflow = cashflow_js
            info = "Undetermined Cash Flow"
        else:
            cashflow = fetchObject(cashflow_js,entity.cashflows)
            info = f"Cash Flow: {cashflow.cashflow_name}" if cashflow else None

        if not cashflow:
            return render(request, "report_panel_transaction.html")
    elif report_js == "tb":
        account_js = request.GET.get("account")
        control_js = request.GET.get("control")
        account = fetchObject(account_js,entity.accounts)
        control = None
        info = None
        if account:
            account_type = account.account_type
            if account_type == "bank":
                control = fetchObject(control_js,entity.banks)
                info = f"Account : {account.account_name} ({control.bank_name})"
            elif account_type == "tax":
                control = fetchObject(control_js,entity.taxes)
                info = f"Account : {account.account_name} ({control.tax_name})"
            else:
                info = f"Account : {account.account_name}"
        else:
            return render(request, "report_panel_transaction.html")

    cutoff_js = request.GET.get("cutoffs")
    fund_js = request.GET.get("funds")
    special_js = request.GET.get("specials")
    unapproved_js = request.GET.get("unapproved")
    period_range = request.GET.get("period")
    
    period = readToken(request,cutoff_js) if cutoff_js else None
    period_js = period.split("-")[0] if period else None

    previous_2,previous_1,previous,current,prev,curr,_=get_entries_4(request,entity,period_js,cutoff_js,fund_js,special_js,unapproved_js)
    
    entries = []
    cash_entries = []
    noncash_entries = []
    journals = []
    remove_map = {}
    amount = 0
    if period_range in ["current","previous"]:

        if report_js == "cashflow":
            if period_range == "current":
                entries = current
            elif period_range == "previous":
                entries = previous
            amount,journals = 0, None
            amount,journals = cashflow_journal_helper(entity,entries,cashflow)
        if report_js == "tb":
            if period_range == "current":
                entries = current.filter(entry_journal=OuterRef("pk"))
            elif period_range == "previous":
                entries = previous.filter(entry_journal=OuterRef("pk"))
            journals = journals.annotate(has_entries=Exists(entries)).filter(has_entries=True)

    if journals:
        engine_delete=DeleteEntry(request,entity)
        journals=list(journals)
        remove_map=engine_delete.process_bulk(journals)
        if report_js == "cashflow":
            for j in journals:
                j.reload = report
                j.cashflow = str(cashflow.token) if cashflow not in [None,"noncashflow","undetermined_cashflow"] else cashflow
                j.remove=remove_map.get(j.token,False)
                if j.entries.filter(entry_remittance_type="dep").exists():
                    j.dep = True
                if j.entries.filter(entry_remittance_type="col").exists():
                    j.col = True
        elif report_js == "tb":
            for j in journals:
                j.reload = report
                j.remove=remove_map.get(j.token,False)
                if j.entries.filter(entry_remittance_type="dep").exists():
                    j.dep = True
                if j.entries.filter(entry_remittance_type="col").exists():
                    j.col = True

    context = {
        "cashflow": cashflow,
        "period": period_range,
        "journals":journals,
        "amount":amount,
        "type":report,
    }
    html_journal = render_to_string("report_panel_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})
    
