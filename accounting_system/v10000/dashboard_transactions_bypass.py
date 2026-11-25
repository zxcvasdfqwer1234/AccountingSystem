from collections import defaultdict
from datetime import datetime
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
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
from ..models import Profile
from ..common import CumulativeAccount
from .static_others import ENTRY_CONTROL
from .unified_functions_main import getList,getListBooks,getListBudgets,getListAttachments,getListFieldAccounts,getListAccounts,getListOffices
from .unified_functions_aux import fetchObject,resolveEntity,permCheck,updateBreadcrumbs,getJournalPeriod,getGETRequest,getFundLabel,getJournalLabel,getPOSTRequest,safeGet,decimalGet
from .utils.decorators import perm_required,rate_limit
import json
import mimetypes
import os
import pyzipper

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_approved_bypass(request):
    #THIS FUNCTION IS NOT RECOMMENDED, ONLY FOR BYPASS WITHOUT CHECKING IT (LAZYNESS).
    return JsonResponse({"status":"error","message": "Failed to run transaction edit"})  #COMMENT THIS LINE TO USE THIS FUNCTION

    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    user1 = Profile.objects.filter(fullname="Monina P Pugoy").first()
    # journals=entity.journals.filter(Q(journal_approved_status="")|Q(journal_approved_status__isnull=True),journal_date__lte="2026-09-30")
    journals=entity.journals.filter(journal_type="beginning")
    if user1 and journals:
        try:
            for journal in journals:
                try:
                    # journal.journal_approved_status = ""
                    # journal.journal_approved_date = None
                    # journal.journal_approver = None
                    journal.journal_approved_status = "approved"
                    journal.journal_approved_date = timezone.now()
                    journal.journal_approver = user1
                    journal.save()
                except Exception:
                    continue
            return JsonResponse({"status":"success","message": "Succesfully run transaction approve"})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to run transaction approve","error": str(e)})
    return JsonResponse({"status":"error","message": "Failed to run transaction approve."})



@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_edit_bypass(request):
    #THIS FUNCTION IS NOT RECOMMENDED, ONLY FOR BYPASS WITHOUT CHECKING IT (LAZYNESS).
    return JsonResponse({"status":"error","message": "Failed to run transaction edit"})  #COMMENT THIS LINE TO USE THIS FUNCTION

    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        with transaction.atomic():
            bank = entity.banks.filter(bank_code="TF LBP").first()
            correct_bank = entity.banks.filter(bank_code="GF LBP").first()
            fund = entity.funds.filter(fund_code="100").first()

            journals = entity.journals.filter(
                journal_type=f"banks|{str(bank.token)}",
                journal_bank=bank,
                journal_jev__contains="LBP-100-",
                journal_fund=fund,
            )

            for j in journals:
                entries = j.entries.filter(entry_account__account_type="bank")
                for e in entries:
                    if e.entry_bank == bank:
                        e.entry_bank = correct_bank
                        e.save()
                j.journal_type = f"banks|{str(correct_bank.token)}"
                j.journal_bank = correct_bank
                j.save()

            return JsonResponse({"status":"success","message": "Succesfully run transaction bypass"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to run transaction bypass","error": str(e)})


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def other_edit_bypass(request):
    #THIS FUNCTION IS NOT RECOMMENDED, ONLY FOR BYPASS WITHOUT CHECKING IT (LAZYNESS).
    return JsonResponse({"status":"error","message": "Failed to run field bypass"})  #COMMENT THIS LINE TO USE THIS FUNCTION

    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        with transaction.atomic():
            account = entity.accounts.filter(account_code="2-02-01-070").first()
            if not account:
                raise Exception("Account not found")
            
            fields = entity.fields.filter(account=account)
            # return JsonResponse({
            #     "status": "success",
            #     "return": [
            #         {
            #             "account": f.account.account_code,
            #             "code": f.code,
            #             "name": f.name,
            #             "accountable": f.accountable,
            #         }
            #         for f in fields
            #     ],
            # })

            # for f in fields:
            #     f.code = "-"
            #     f.accountable = ""
            #     f.save()

            return JsonResponse({"status":"success","message": "Succesfully run field bypass"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to run field bypass","error": str(e)})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def cashflow_toggle_bypass(request):
    #THIS FUNCTION IS NOT RECOMMENDED, ONLY FOR BYPASS WITHOUT CHECKING IT (LAZYNESS).
    return JsonResponse({"status":"error","message": "Failed to run field cashflow bypass"})  #COMMENT THIS LINE TO USE THIS FUNCTION

    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        with transaction.atomic():
            journals = entity.journals.exclude(journal_type__in=["beginning"])
            for journal in journals:
                if not journal.entries.filter(entry_account__account_type__in=["cash", "bank", "petty"]).exists():
                    journal.journal_cashflow = "false"
                    journal.save()
                    continue
                
                if not journal.entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"]).exists():
                    journal.journal_cashflow = "false"
                    journal.save()
                    continue

                if not journal.journal_cashflow in ["true",True]:
                    journal.journal_cashflow = "true"
                    journal.save()
                    continue

            return JsonResponse({"status":"success","message": "Succesfully run cashflow bypass"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to run cashflow bypass","error": str(e)})


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def creator_bypass(request):
    #THIS FUNCTION IS NOT RECOMMENDED, ONLY FOR BYPASS WITHOUT CHECKING IT (LAZYNESS).
    return JsonResponse({"status":"error","message": "Failed to run field creator bypass"})  #COMMENT THIS LINE TO USE THIS FUNCTION

    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    try:
        with transaction.atomic():
            user = Profile.objects.filter(fullname="Administrator").first()
            user1 = Profile.objects.filter(fullname="Pat Anthony Q Nalugon").first()
            user2 = Profile.objects.filter(fullname="Christine Eunice C Raymonde").first()
            user3 = Profile.objects.filter(fullname="Rolly E Galfo").first()
            fund1 = entity.funds.filter(fund_code="100").first()
            fund2 = entity.funds.filter(fund_code="300").first()
            if user1:
                journals1 = entity.journals.exclude(journal_type__in=["beginning","general","liquidation"]).filter(journal_creator=user1,journal_fund=fund1)
                journals2 = entity.journals.exclude(journal_type__in=["beginning","general","liquidation"]).filter(journal_creator=user1,journal_fund=fund2)

                # return JsonResponse({
                #     "status": "success",
                #     "return": [
                #         {
                #             "date": i.journal_date,
                #             "jev": i.journal_jev,
                #             "type": i.journal_type,
                #             "particulars": i.journal_particulars,
                #         }  for i in journals
                #     ],
                # })
                if user2:
                    for journal in journals1:
                        journal.journal_creator = user2
                        journal.save()
                if user3:
                    for journal in journals2:
                        journal.journal_creator = user3
                        journal.save()

            return JsonResponse({"status":"success","message": "Succesfully run creator bypass"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to run creator bypass","error": str(e)})