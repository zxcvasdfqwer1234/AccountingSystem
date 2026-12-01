from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from .forms_setup import setup_bank_add, setup_fund_add, setup_special_add, setup_cutoff_add, setup_office_add, setup_tax_add, setup_document_add, setup_transaction_add
from .dashboard_logs import create_log
from .journal_engine import DeleteEntry
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity,getFundLabel,getJournalLabel
from .unified_functions_main import getListNames
from .utils.decorators import perm_required,rate_limit
import json

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def setup_view(request,setup):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    match setup:
        case 'bank':
            p_checked = permCheck(request, "setup_bank_view")
            if p_checked is not True:
                return p_checked 
            return setup_banks(request,entity)
        case 'fund':
            p_checked = permCheck(request, "setup_fund_view")
            if p_checked is not True:
                return p_checked 
            return setup_funds(request,entity)
        case 'special':
            p_checked = permCheck(request, "setup_special_view")
            if p_checked is not True:
                return p_checked 
            return setup_specials(request,entity)
        case 'cutoff':
            p_checked = permCheck(request, "setup_cutoff_view")
            if p_checked is not True:
                return p_checked 
            return setup_cutoffs(request,entity)
        case 'office':
            p_checked = permCheck(request, "setup_office_view")
            if p_checked is not True:
                return p_checked 
            return setup_offices(request,entity)
        case 'tax':
            p_checked = permCheck(request, "setup_tax_view")
            if p_checked is not True:
                return p_checked 
            return setup_taxes(request,entity)
        case 'transaction':
            p_checked = permCheck(request, "setup_transaction_view")
            if p_checked is not True:
                return p_checked 
            return setup_transactions(request,entity)
        case 'document':
            p_checked = permCheck(request, "setup_document_view")
            if p_checked is not True:
                return p_checked 
            return setup_documents(request,entity)
        case 'name':
            p_checked = permCheck(request, "journal_view")
            if p_checked is not True:
                return p_checked 
            return setup_names(request,entity)
        case 'beginning':
            p_checked = permCheck(request, "setup_beginning_view")
            if p_checked is not True:
                return p_checked 
            return setup_beginning(request,entity)
        
def setup_banks(request,entity):
    setup = entity.banks.all()
    setup.type = 'bank'
    setup.name = 'Bank'
    setup.button = 'Bank'
    setup.empty = 'No Banks Found'
    setup.head1 = 'Bank Code'
    setup.head2 = 'Bank Name'
    setup.head3 = 'Bank Account Number'
    setup.head4 = 'Bank Branch'
    setup.head5 = 'Bank Abbreviation'
    setup.head6 = 'Bank Description'
    setup.url = ''

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
        
    breadcrumbs = updateBreadcrumbs(request, "Banks", url=reverse('setup_view',args=['bank']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_funds(request,entity):
    setup = entity.funds.all()
    setup.type = 'fund'
    setup.name = 'Fund'
    setup.button = 'Fund'
    setup.empty = 'No Funds Found'
    setup.head1 = 'Fund Code'
    setup.head2 = 'Fund Name'
    setup.head3 = 'Fund Description'
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Funds", url=reverse('setup_view',args=['fund']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_specials(request,entity):
    setup = entity.specials.all()
    setup.type = 'special'
    setup.name = 'Special Account'
    setup.button = 'Special Account'
    setup.empty = 'No Special Account Found'
    setup.head1 = 'Special Account Code'
    setup.head2 = 'Special Account Name'
    setup.head3 = 'Special Account Description'
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Special Accounts", url=reverse('setup_view',args=['special']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_cutoffs(request,entity):
    setup = entity.cutoffs.all()
    setup.type = 'cutoff'
    setup.name = 'Cutoff'
    setup.button = 'Cutoff'
    setup.empty = 'No Cutoff Found'
    setup.head1 = 'Cutoff Date'
    setup.head2 = 'Cutoff Label'
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Cutoffs", url=reverse('setup_view',args=['cutoff']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_offices(request,entity):
    setup = entity.offices.all()
    setup.type = 'office'
    setup.name = 'Responsibility Center'
    setup.empty = 'No Offices Found'
    setup.button = 'Office'
    setup.head1 = 'Office Code'
    setup.head2 = 'Office Name'
    setup.head3 = 'Office In Charge'
    setup.head4 = 'Office Description'

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
        
    breadcrumbs = updateBreadcrumbs(request, "Responsibility Centers", url=reverse('setup_view',args=['office']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_taxes(request,entity):
    setup = entity.taxes.all()
    setup.type = 'tax'
    setup.name = 'Tax Classification'
    setup.empty = 'No Tax Classification Found'
    setup.button = 'Tax Classification'
    setup.head1 = 'Alphanumeric Tax Code'
    setup.head2 = 'Tax Rate'
    setup.head3 = 'Tax Name'
    setup.head4 = 'Tax Description'

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
        
    breadcrumbs = updateBreadcrumbs(request, "Tax classifications", url=reverse('setup_view',args=['tax']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_transactions(request,entity):
    setup = entity.transactions.all()
    setup.type = 'transaction'
    setup.name = 'Transactions'
    setup.empty = 'No Transaction Found'
    setup.button = 'Transactions'
    setup.head1 = 'Code'
    setup.head2 = 'Name'
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
        
    breadcrumbs = updateBreadcrumbs(request, "Transactions", url=reverse('setup_view',args=['transaction']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_documents(request,entity):
    setup = entity.documents.all()
    setup.type = 'document'
    setup.name = 'Documents'
    setup.empty = 'No Documents Found'
    setup.button = 'Documents'
    setup.head1 = 'Code'
    setup.head2 = 'Name'
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
        
    breadcrumbs = updateBreadcrumbs(request, "Documents", url=reverse('setup_view',args=['document']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_names(request,entity):
    setup = getListNames(request,entity)
    setup.type = 'name'
    setup.name = 'Names'
    setup.empty = 'No Names Found'
    setup.head1 = 'Name'
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
        
    breadcrumbs = updateBreadcrumbs(request, "Names", url=reverse('setup_view',args=['name']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

def setup_beginning(request,entity):
    setup = entity.journals.filter(journal_type="beginning").order_by("journal_fund","journal_particulars")
    setup.type = 'beginning'
    setup.name = 'Beginning Balances'
    setup.empty = 'No Beginning Balances Found'
    setup.button = 'Beginning Balance'
    setup.head1 = 'Fund'
    setup.head2 = 'Particulars'
    engine_delete = DeleteEntry(request,entity)
    for g in setup:
        g.reload = "setup"
        g.fund = getFundLabel(request,entity,g.journal_fund_id)
        g.type = getJournalLabel(request,entity,g.journal_type)
        g.remove = engine_delete.process(g)
        
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        html_body = render_to_string("setup_panel_list.html", {
            'entity': entity,
            'setup': setup,
            }, request=request)
        return JsonResponse({"html_body": html_body})
    
    breadcrumbs = updateBreadcrumbs(request, "Beginning Balances", url=reverse('setup_view',args=['beginning']))
    return render(request, 'setup_panel.html', {
        'entity': entity,
        'setup': setup,
        'year': now().year,
        'breadcrumbs': breadcrumbs
    })

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def setup_get(request,setup):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    result = None
    message = ""
    context = {}
    if request.method == 'POST':
        match setup:
            case 'bank':
                result,item,message = add_bank(request,entity)
            case 'fund':
                result,item,message = add_fund(request,entity)
            case 'special':
                result,item,message = add_special(request,entity)
            case 'cutoff':
                result,item,message = add_cutoff(request,entity)
            case 'office':
                result,item,message = add_office(request,entity)
            case 'tax':
                result,item,message = add_tax(request,entity)
            case 'transaction':
                result,item,message = add_transaction(request,entity)
            case 'document':
                result,item,message = add_document(request,entity)
        if result == "success":
            modal = "Update"
            mode = "view"
            setup = setup
            token = item.token
        else:
            return JsonResponse({"status": result, "message": "Failed to save item","error": message})
    else:
        token = request.GET.get("token")
        if token:
            modal = "Update"
            mode = request.GET.get("mode")
        else:
            modal = "Add new"
            mode = "add"
    match setup:
        case 'bank':
            item = fetchObject(token,entity.banks)
            context = {
                'modal_title': f"{modal} bank",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'fund':
            item = fetchObject(token,entity.funds)
            context = {
                'modal_title': f"{modal} fund",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'special':
            item = fetchObject(token,entity.specials)
            context = {
                'modal_title': f"{modal} special account",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'cutoff':
            item = fetchObject(token,entity.cutoffs)
            context = {
                'modal_title': f"{modal} cutoff",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'office':
            item = fetchObject(token,entity.offices)
            context = {
                'modal_title': f"{modal} office",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'tax':
            item = fetchObject(token,entity.taxes)
            context = {
                'modal_title': f"{modal} tax classification",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'transaction':
            item = fetchObject(token,entity.transactions)
            context = {
                'modal_title': f"{modal} transaction type",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }
        case 'document':
            item = fetchObject(token,entity.documents)
            context = {
                'modal_title': f"{modal} document",
                'mode': mode,
                'setup': setup,
                'token': token,
                'item': item
            }

    html_modal = render_to_string("setup_panel_new_modal.html",context,request)
    return JsonResponse({"html_modal":html_modal,"status":result,"message":message})

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def setup_multi(request,setup):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    
    match setup:
        case 'bank':
            p_checked = permCheck(request, "setup_bank_view")
            if p_checked is not True:
                return p_checked
        case 'fund':
            p_checked = permCheck(request, "setup_fund_view")
            if p_checked is not True:
                return p_checked 
        case 'special':
            p_checked = permCheck(request, "setup_special_view")
            if p_checked is not True:
                return p_checked 
        case 'cutoff':
            p_checked = permCheck(request, "setup_cutoff_view")
            if p_checked is not True:
                return p_checked 
        case 'office':
            p_checked = permCheck(request, "setup_office_view")
            if p_checked is not True:
                return p_checked 
        case 'tax':
            p_checked = permCheck(request, "setup_tax_view")
            if p_checked is not True:
                return p_checked 
        case 'transaction':
            p_checked = permCheck(request, "setup_transaction_view")
            if p_checked is not True:
                return p_checked 
        case 'document':
            p_checked = permCheck(request, "setup_document_view")
            if p_checked is not True:
                return p_checked 
        case 'beginning':
            p_checked = permCheck(request, "setup_beginning_view")
            if p_checked is not True:
                return p_checked 
        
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
                        match setup:
                            case 'bank':
                                code = safe_get(row,0).strip()
                                name = safe_get(row,1).strip()
                                account = safe_get(row,2).strip()
                                branch = safe_get(row,3).strip()
                                abbrv = safe_get(row,4).strip()
                                description = safe_get(row,5).strip()
                                
                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.banks.filter(bank_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = setup_added = entity.banks.create(
                                    bank_code = code,
                                    bank_name = name,
                                    bank_account_number = account,
                                    bank_branch = branch,
                                    bank_abbrv = abbrv,
                                    bank_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'fund':
                                code = safe_get(row,0).strip()
                                name = safe_get(row,1).strip()
                                description = safe_get(row,2).strip()
                                
                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.funds.filter(fund_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = entity.funds.create(
                                    fund_code = code,
                                    fund_name = name,
                                    fund_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'special':
                                code = safe_get(row,0).strip()
                                name = safe_get(row,1).strip()
                                description = safe_get(row,2).strip()
                                
                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.specials.filter(special_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = entity.specials.create(
                                    special_code = code,
                                    special_name = name,
                                    special_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'cutoff':
                                date = safe_get(row,0).strip()
                                description = safe_get(row,1).strip()

                                if not date or not description:
                                    raise Exception("Date or description is missing") 
                                exists = entity.cutoffs.filter(cutoff_date=date).first()
                                if exists:
                                    raise Exception("Duplicate date") 
                                setup_added = entity.cutoffs.create(
                                    cutoff_date = date,
                                    cutoff_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'office':
                                code = safe_get(row,0).strip()
                                name = safe_get(row,1).strip()
                                description = safe_get(row,2).strip()
                                incharge = safe_get(row,3).strip()

                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.offices.filter(office_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = entity.offices.create(
                                    office_code = code,
                                    office_name = name,
                                    office_description = description,
                                    office_incharge = incharge,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'tax':
                                code = safe_get(row,0).strip()
                                rate = safe_get(row,1).strip()
                                name = safe_get(row,2).strip()
                                description = safe_get(row,3).strip()

                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.taxes.filter(tax_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = entity.taxes.create(
                                    tax_code = code,
                                    tax_rate = rate,
                                    tax_name = name,
                                    tax_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'transaction':
                                code = safe_get(row,0).strip()
                                name = safe_get(row,1).strip()
                                description = safe_get(row,2).strip()

                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.transactions.filter(transaction_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = entity.transactions.create(
                                    transaction_code = code,
                                    transaction_name = name,
                                    transaction_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                            case 'document':
                                code = safe_get(row,0).strip()
                                name = safe_get(row,1).strip()
                                description = safe_get(row,2).strip()

                                if not code or not name:
                                    raise Exception("Code or name is missing") 
                                exists = entity.documents.filter(document_code=code).first()
                                if exists:
                                    raise Exception("Duplicate code") 
                                setup_added = entity.documents.create(
                                    document_code = code,
                                    document_name = name,
                                    document_description = description,
                                    entity_id = request.entity.token
                                )
                                create_log(request,entity,setup,"add","",setup_added)
                except Exception as e:
                    logger["message"] = str(e)
                    errors.append(logger)
                    continue
            if errors:
                return JsonResponse({"status": "info", "message": f"Succeedded in importing but may not include invalid {setup}", "error":errors})
            else:                
                return JsonResponse({"status": "success", "message": "Succeedded in importing"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": f"Failed to import {setup}","error": str(e)})
    return JsonResponse({"status": "error", "message": f"Failed to import {setup}"})

def safe_get(row, idx):
    return row[idx] if idx < len(row) else "" 

def add_bank(request,entity):
    form = setup_bank_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            bank_code = data["bank_code"]
            bank_name = data["bank_name"]
            bank_account_number = data["bank_account_number"]
            bank_branch = data["bank_branch"]
            bank_abbrv = data["bank_abbrv"]
            bank_description = data["bank_description"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.banks)
            if setup:
                p_checked = permCheck(request, "setup_bank_edit", mode="json")
                if p_checked is not True:
                    return p_checked 
                exists = entity.banks.filter(bank_code=bank_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"bank","update","",setup)
                setup.bank_code = bank_code
                setup.bank_name = bank_name
                setup.bank_account_number = bank_account_number
                setup.bank_branch = bank_branch
                setup.bank_abbrv = bank_abbrv
                setup.bank_description = bank_description
                setup.save()
                create_log(request,entity,"bank","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_bank_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.banks.filter(bank_code=bank_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.banks.create(
                    bank_code = bank_code,
                    bank_name = bank_name,
                    bank_account_number = bank_account_number,
                    bank_branch = bank_branch,
                    bank_abbrv = bank_abbrv,
                    bank_description = bank_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"bank","add","",setup)
            return "success", setup, f"{bank_name} has been saved"
    except Exception as e:
        return "error", None, str(e)      

def add_fund(request,entity):
    form = setup_fund_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            fund_code = data["fund_code"]
            fund_name = data["fund_name"]
            fund_description = data["fund_description"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.funds)
            if setup:
                p_checked = permCheck(request, "setup_fund_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.funds.filter(fund_code=fund_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"fund","update","",setup)
                setup.fund_code = fund_code
                setup.fund_name = fund_name
                setup.fund_description = fund_description
                setup.save()
                create_log(request,entity,"fund","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_fund_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.funds.filter(fund_code=fund_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.funds.create(
                    fund_code = fund_code,
                    fund_name = fund_name,
                    fund_description = fund_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"fund","add","",setup)
            return "success", setup, f"{fund_name} has been saved"
    except Exception as e:
        return "error", None, str(e)   

def add_special(request,entity):
    form = setup_special_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            special_code = data["special_code"]
            special_name = data["special_name"]
            special_description = data["special_description"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.specials)
            if setup:
                p_checked = permCheck(request, "setup_special_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.specials.filter(special_code=special_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"special","update","",setup)
                setup.special_code = special_code
                setup.special_name = special_name
                setup.special_description = special_description
                setup.save()
                create_log(request,entity,"special","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_special_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.specials.filter(special_code=special_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.specials.create(
                    special_code = special_code,
                    special_name = special_name,
                    special_description = special_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"special","add","",setup)
            return "success", setup, f"{special_name} has been saved"
    except Exception as e:
        return "error", None, str(e)   

def add_cutoff(request,entity):
    form = setup_cutoff_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            cutoff_date = data["cutoff_date"]
            cutoff_description = data["cutoff_description"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.cutoffs)
            if setup:
                p_checked = permCheck(request, "setup_cutoff_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.cutoffs.filter(cutoff_date=cutoff_date).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Date already exists")
                log = create_log(request,entity,"cutoff","update","",setup)
                setup.cutoff_date = cutoff_date
                setup.cutoff_description = cutoff_description
                setup.save()
                create_log(request,entity,"cutoff","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_cutoff_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.cutoffs.filter(cutoff_date=cutoff_date).first()
                if exists:
                    raise Exception("Date already exists")
                setup = entity.cutoffs.create(
                    cutoff_date = cutoff_date,
                    cutoff_description = cutoff_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"cutoff","add","",setup)
            return "success", setup, f"{cutoff_date} has been saved"
    except Exception as e:
        return "error", None, str(e)   

def add_office(request,entity):
    form = setup_office_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            office_code = data["office_code"]
            office_name = data["office_name"]
            office_description = data["office_description"]
            office_incharge = data["office_incharge"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.offices)
            if setup:
                p_checked = permCheck(request, "setup_office_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.offices.filter(office_code=office_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"office","update","",setup)
                setup.office_code = office_code
                setup.office_name = office_name
                setup.office_description = office_description
                setup.office_incharge = office_incharge
                setup.save()
                create_log(request,entity,"office","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_office_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.offices.filter(office_code=office_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.offices.create(
                    office_code = office_code,
                    office_name = office_name,
                    office_description = office_description,
                    office_incharge = office_incharge,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"office","add","",setup)
            return "success", setup, f"{office_name} has been saved"
    except Exception as e:
        return "error", None, str(e)   
        
def add_tax(request,entity):
    form = setup_tax_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            tax_code = data["tax_code"]
            tax_rate = data["tax_rate"]
            tax_name = data["tax_name"]
            tax_description = data["tax_description"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.taxes)
            if setup:
                p_checked = permCheck(request, "setup_tax_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.taxes.filter(tax_code=tax_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"tax","update","",setup)
                setup.tax_code = tax_code
                setup.tax_rate = tax_rate
                setup.tax_name = tax_name
                setup.tax_description = tax_description
                setup.save()
                create_log(request,entity,"tax","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_tax_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.taxes.filter(tax_code=tax_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.taxes.create(
                    tax_code = tax_code,
                    tax_rate = tax_rate,
                    tax_name = tax_name,
                    tax_description = tax_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"tax","add","",setup)
            return "success", setup, f"{tax_name} has been saved"
    except Exception as e:
        return "error", None, str(e)   

def add_transaction(request,entity):
    form = setup_transaction_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            transaction_code = data["transaction_code"]
            transaction_name = data["transaction_name"]
            transaction_description = data["transaction_description"]
            token = request.POST.get("token")
            setup = fetchObject(token,entity.transactions)
            if setup:
                p_checked = permCheck(request, "setup_transaction_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.transactions.filter(transaction_code=transaction_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"transaction","update","",setup)
                setup.transaction_code = transaction_code
                setup.transaction_name = transaction_name
                setup.transaction_description = transaction_description
                setup.save()
                create_log(request,entity,"transaction","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_transaction_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.transactions.filter(transaction_code=transaction_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.transactions.create(
                    transaction_code = transaction_code,
                    transaction_name = transaction_name,
                    transaction_description = transaction_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"transaction","add","",setup)
            return "success", setup, f"{transaction_name} has been saved"
    except Exception as e:
        return "error", None, str(e)   

def add_document(request,entity):
    form = setup_document_add(request.POST)
    if not form.is_valid():
        error_messages = [
            f"{form.fields[fields].label}: {err}"
            for fields, errors in form.errors.items()
            for err in errors
        ]
        return JsonResponse({"status": "error","message":error_messages})
    try:
        with transaction.atomic():
            data = form.mapped_data
            document_code = data["document_code"]
            document_name = data["document_name"]
            document_description = data["document_description"]

            token = request.POST.get("token")
            setup = fetchObject(token,entity.documents)
            if setup:
                p_checked = permCheck(request, "setup_document_edit", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.documents.filter(document_code=document_code).exclude(pk=setup.pk).first()
                if exists:
                    raise Exception("Code already exists")
                log = create_log(request,entity,"document","update","",setup)
                setup.document_code = document_code
                setup.document_name = document_name
                setup.document_description = document_description
                setup.save()
                create_log(request,entity,"document","update","",setup,log)
            else:
                p_checked = permCheck(request, "setup_document_add", mode="json")
                if p_checked is not True:
                    return p_checked
                exists = entity.documents.filter(document_code=document_code).first()
                if exists:
                    raise Exception("Code already exists")
                setup = entity.documents.create(
                    document_code = document_code,
                    document_name = document_name,
                    document_description = document_description,
                    entity_id = request.entity.token
                )
                create_log(request,entity,"document","add","",setup)
            return "success", setup, f"{document_name} has been saved"
    except Exception as e:
        return "error", None, str(e)   
    
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def setup_delete(request,setup):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
    if request.method == 'POST':         
        match setup:
            case 'bank':
                p_checked = permCheck(request, "setup_bank_delete")
                if p_checked is not True:
                    return p_checked
                return remove_bank(request,entity)
            case 'fund':
                p_checked = permCheck(request, "setup_fund_delete")
                if p_checked is not True:
                    return p_checked
                return remove_fund(request,entity)
            case 'special':
                p_checked = permCheck(request, "setup_special_delete")
                if p_checked is not True:
                    return p_checked
                return remove_special(request,entity)
            case 'cutoff':
                p_checked = permCheck(request, "setup_cutoff_delete")
                if p_checked is not True:
                    return p_checked
                return remove_cutoff(request,entity)
            case 'office':
                p_checked = permCheck(request, "setup_office_delete")
                if p_checked is not True:
                    return p_checked
                return remove_office(request,entity)
            case 'tax':
                p_checked = permCheck(request, "setup_tax_delete")
                if p_checked is not True:
                    return p_checked
                return remove_tax(request,entity)
            case 'transaction':
                p_checked = permCheck(request, "setup_transaction_delete")
                if p_checked is not True:
                    return p_checked
                return remove_transaction(request,entity)
            case 'document':
                p_checked = permCheck(request, "setup_document_delete")
                if p_checked is not True:
                    return p_checked
                return remove_document(request,entity)

def remove_bank(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.banks)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.bank_name == confirm:
                create_log(request,entity,"bank","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove bank"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove bank","error": "Bank is protected"})
    except Exception as e:
        return JsonResponse({"status": "error", "message": "Failed to remove bank","error":str(e)})
      
def remove_fund(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.funds)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.fund_name == confirm:
                create_log(request,entity,"fund","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove fund"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove fund","error": "Fund is protected"})
    except Exception as e:
        return JsonResponse({"status": "error", "message": "Failed to remove fund","error":str(e)})
      
def remove_special(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.specials)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.special_name == confirm:
                create_log(request,entity,"special","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove special account"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove special account","error": "Special account is protected"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to remove special account","error":str(e)})
      
def remove_cutoff(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.cutoffs)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.cutoff_description == confirm:
                create_log(request,entity,"cutoff","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove cutoff"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove cutoff","error": "Cutoff is protected"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to remove cutoff","error":str(e)})
      
def remove_office(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.offices)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.office_name == confirm:
                create_log(request,entity,"office","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove office"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove office","error": "Office is protected"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to remove office","error":str(e)})
      
def remove_tax(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.taxes)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.tax_code == confirm:
                create_log(request,entity,"tax","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove tax classification"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove tax classification","error": "Tax classification is protected"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to remove tax classification","error":str(e)})
    
def remove_transaction(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.transactions)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.transaction_name == confirm:
                create_log(request,entity,"transaction","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove transaction type"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove transaction","error": "Transaction is protected"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to remove transaction type","error":str(e)})
    
def remove_document(request,entity):
    token = request.POST.get("token")
    setup = fetchObject(token,entity.documents)
    confirm = request.POST['confirm']
    try:
        with transaction.atomic():
            if setup.document_name == confirm:
                create_log(request,entity,"document","delete","",setup)
                setup.delete()
                return JsonResponse({"status":"success","message": f"{confirm} has been removed"})
            else:
                return JsonResponse({"status":"error","message": "Failed to remove document"})
    except ProtectedError as e:
        return JsonResponse({"status":"error","message": "Failed to remove document","error": "Document is protected"})
    except Exception as e:
        return JsonResponse({"status":"error","message": "Failed to remove document","error":str(e)})
      
@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
@perm_required("journal_view", mode="json")
def setup_journal(request,setup):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
        
    setup_js = request.GET.get("setup")
    setup_item = None
    info = None
    journals = None
    match setup:
        case 'office':
            setup_item = fetchObject(setup_js,entity.offices)
            if not setup_item:
                return redirect(reverse("setup_view",args=[setup]))
            info = f"Office: {setup_item.office_name}"
            journals = entity.journals.select_related("journal_fund","journal_bank").filter(journal_office=setup_item).distinct()
        case 'transaction':
            setup_item = fetchObject(setup_js,entity.transactions)
            if not setup_item:
                return redirect(reverse("setup_view",args=[setup]))
            info = f"Transaction Type: {setup_item.transaction_name}"
            journals = entity.journals.select_related("journal_fund","journal_bank").filter(journal_transaction=setup_item).distinct()
        case 'name':
            info = f"Name: {setup_js}"
            journals = entity.journals.select_related("journal_fund","journal_bank").filter(journal_name=setup_js).distinct()

    if journals:
        journals = journals.order_by("-journal_date","-journal_jev")

    engine_delete=DeleteEntry(request,entity)
    journals=list(journals)
    remove_map=engine_delete.process_bulk(journals)
    for j in journals:
        j.reload = "setup"
        j.remove=remove_map.get(j.token,False)
        if j.entries.filter(entry_remittance_type="dep").exists():
            j.dep = True
        if j.entries.filter(entry_remittance_type="col").exists():
            j.col = True

    context = {
        "journals":journals,
        "type":"setup",
    }
    html_journal = render_to_string("setup_panel_transaction.html",context,request)
    return JsonResponse({"html_journal":html_journal,"info":info})