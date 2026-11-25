from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.db.models.functions import ExtractYear
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_protect
from .dashboard_transactions import balance,transaction_save_helper
from .forms_transaction import form_transaction_new,form_transaction_beginning_new,form_transaction_regular_new,form_transaction_collection_new
from .utils.decorators import rate_limit
from .unified_functions_main import getList
from .unified_functions_aux import resolveEntity,parseDate,permCheck,updateBreadcrumbs,fetchObject,resolveValue
import json


JOURNAL_FIELDS = ["id", #0
                  "fund", #1
                  "date", #2
                  "jev", #3
                  "ref", #4
                  "type", #5
                  "bank", #6
                  "field_7", #7
                  "cashflow", #8
                  "check", #9
                  "field_10", #10
                  "deposit", #11
                  "name", #12
                  "office", #13
                  "particulars", #14
                  "obr", #15
                  "created", #16
                  "status", #17
                  "field_18", #18
                  "field_19", #19
                  "field_20", #20
                  "field_21", #21
                  "ref_book", #22
                  "ref_bank", #23
                  "transaction", #24
                  "entries", #25
                  "remittance_id", #26
                  "remittance_type", #27
                  "approved_status", #28
                  "approved_date", #29
                  "field_30", #30
                  "field_31", #31
                  "field_32", #32
                  "field_33", #33
                  "exists" #34
                  ]

ENTRY_FIELDS = ["id", #0
                "journal", #1
                "special", #2
                "cashflow", #3
                "account", #4
                "bank", #5
                "tax", #6
                "prior", #7
                "tax_subsidiary", #8
                "subsidiary", #9
                "inventory", #10
                "investment_property", #11
                "property", #12
                "intangible", #13
                "bio", #14
                "progress", #15
                "others", #16
                "prior_jev", #17
                "particulars", #18
                "debit", #19
                "credit", #20
                "debit_formula", #21
                "credit_formula", #22
                "remittance_id", #23
                "remittance_type", #24
                "remittance_number", #25
                "remittance_name", #26
                "field_27", #27
                "field_28", #28
                "field_29", #29
                "field_30", #30
                "cash", #31
                "field_32", #32
                "field_33", #33
                "field_34", #34
                "field_35", #35
                ]

@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_bulk_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response
        
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["books","funds","specials","banks","taxes",
                                "accounts","cashflows","transactions","names","journals",
                                "subsidiaries","inventories","properties","properties_inv","intangibles","bioassets","progress","others"])
    

    breadcrumbs = updateBreadcrumbs(request, "Import", url=reverse('transaction_bulk_view'))

    return render(request, "transaction_bulk.html", {
        "entity": entity,
        "funds": funds,
        "books": books,
        "office": "",
        "transactions": transactions,
        "names": names,
        "specials": specials,
        "cashflows": cashflows,
        "accounts": accounts,
        "banks": banks,
        "taxes": taxes,
        "subsidiaries": subsidiaries,
        "inventories": inventories,
        "properties": properties,
        "properties_inv": properties_inv,
        "intangibles": intangibles,
        "bioassets": bioassets,
        "progress": progress,
        "others": others,
        "journals": journals,
        "breadcrumbs":breadcrumbs,
        "year": now().year,
    })


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_bulk_save(request,mode="import"):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    if request.method=="POST":
        try:
            data = json.loads(request.body.decode("utf-8"))
            
            imports = data.get("imports", [])
            imports = json.loads(imports) if imports else {}
            selected = data.get("selected", [])

            MAPPINGS = {
                "fund": imports.get("fund", {}),
                "type": imports.get("type", {}),
                "bank": imports.get("bank", {}),
                "office": imports.get("office", {}),
                "name": imports.get("payee", {}),
                "transaction": imports.get("transaction", {}),
                "special": imports.get("special", {}),
                "cashflow": imports.get("cashflow", {}),
                "account": imports.get("account", {}),
                "bank": imports.get("bank", {}),
                "tax": imports.get("tax", {}),
                "prior": imports.get("account", {}),
                "prior_jev": imports.get("prior_jev", {}),
                "subsidiary": imports.get("subsidiary", {}),
                "inventory": imports.get("inventory", {}),
                "investment_property": imports.get("investment_property", {}),
                "property": imports.get("property", {}),
                "intangible": imports.get("intangible", {}),
                "bio": imports.get("bio", {}),
                "progress": imports.get("progress", {}),
                "others": imports.get("others", {}),
            }

            #JOURNALS
            selected = {str(x) for x in selected}
            import_journals = imports["journal"]
            journals = {}
            for row in import_journals:
                for journal_id, value in row.items():
                    if str(journal_id) not in selected:
                        continue
                    journals.setdefault(journal_id, []).append(value)

            journal_records = []
            for journal_id, values in journals.items():
                journal = {"journal_id": journal_id}

                for i, field in enumerate(JOURNAL_FIELDS):
                    value = values[i] if i < len(values) else ""

                    if field in MAPPINGS:
                        value = resolveValue(MAPPINGS[field], value)

                    journal[field] = value

                journal_records.append(journal)

            #ENTRIES
            import_entries = imports["entry"]
            entries = {}
            for row in import_entries:
                for entry_id, value in row.items():
                    entries.setdefault(entry_id, []).append(value)

            entry_records = []
            for entry_id, values in entries.items():
                entry = {"entry_id": entry_id}

                for i, field in enumerate(ENTRY_FIELDS):
                    value = values[i] if i < len(values) else ""

                    if field in ["subsidiary","inventory","investment_property","property","intangible","bio","progress","others","prior_jev"]:
                        if value:
                            account_index = ENTRY_FIELDS.index("account")
                            account_value = values[account_index] if account_index < len(values) else ""
                        else:
                            account_value = ""
                    else:
                        account_value = ""
                    key = f"{value}{account_value}"

                    if field in MAPPINGS:
                        value = resolveValue(MAPPINGS[field], key)

                    entry[field] = value

                entry_records.append(entry)

            version = imports["version"]
            errors = None
            if version:
                if int(version) >= 1 and int(version) <= 6:
                    passed,errors = validate_import_v1(request,entity,journal_records,entry_records)
                elif int(version) > 7:
                    pass
            if errors:
                return JsonResponse({"status":"info","message": "Import finished", "succeeded": passed, "error": errors})
            else:
                return JsonResponse({"status":"success","message": "Import finished", "succeeded": passed})
        except Exception as e:
            return JsonResponse({"status":"error","message": "Failed to import journals","error":str(e)})
    
    return JsonResponse({"status":"error","message": "Failed to import journals"})
    
def validate_import_v1(request,entity,import_journals,import_entries):

    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["subsidiaries","inventories","properties","properties_inv","intangibles","bioassets","progress","others"])

    entry_lookup = {entry["entry_id"]: entry
        for entry in import_entries
    }
    passed = []
    errors = []
    for row_no, journal in enumerate(import_journals, start=1):
        logger = {
            "row": row_no,
            "journal_id": journal.get("journal_id"),
            "status": "failed",
            "message": "",
        }
        try:
            journal_id = journal.get("journal_id")
            if not journal_id:
                logger["message"] = "Journal ID is missing"
                errors.append(logger)
                continue

            import_date = journal.get("date")
            import_fund = journal.get("fund")
            import_book = journal.get("type")
            import_bank = journal.get("bank")
            import_cashflow = journal.get("cashflow")
            import_transaction = journal.get("transaction")
            import_jev = journal.get("jev")
            import_ref = journal.get("ref")
            import_check = journal.get("check")
            import_obr = journal.get("obr")
            import_office = journal.get("office")
            import_name = journal.get("name")
            import_particulars = journal.get("particulars")
            import_entry = journal.get("entries")
            import_rem_id = journal.get("remittance_id")
            import_rem_type = journal.get("remittance_type")
                            
            jev = None
            ref = None
            check = None
            obr = None
            office = None
            name = None
            particulars = None
            preparer = None
            signatory = None

            data = {
                "entries": [],
                "entries_attachment": [],
                "entries_budget": [],
                "form": {},
                "form_budget": {
                    "": "",
                    "obr": "",
                },
            }

            journal_row = {}
            journal_budget = {}

            date = parseDate(import_date)
            fund = fetchObject(import_fund,entity.funds,"token")
            if import_book in ["general","liquidation","cash","beginning","collection"]:
                book = import_book
            else:
                import_book = fetchObject(import_book,entity,"token")
                if import_book:
                    book = f"banks|{import_book}"
                else:
                    book = None
            cash = import_cashflow
            transaction = fetchObject(import_transaction,entity.transactions)
            jev = import_jev
            ref = import_ref
            check = import_check
            obr = import_obr
            office = fetchObject(import_office,entity.offices,"token")
            name = import_name
            particulars = import_particulars

            journal_row["date"] = date
            journal_row["fund"] = fund
            journal_row["book"] = book
            journal_row["cash"] = cash
            journal_row["transaction"] = transaction
            journal_row["jev"] = jev
            journal_row["ref"] = ref
            journal_row["check"] = check
            journal_row["office"] = office
            journal_row["name"] = name
            journal_row["particulars"] = particulars
            journal_row["preparer"] = preparer
            journal_row["signatory"] = signatory
            journal_row["imported"] = journal_id
            
            journal_budget["obr"] = obr

            form_type = form_transaction_new(journal_row)
            if not form_type.is_valid():
                logger["message"] = "Invalid journal data"
                logger["errors"] = form_type.errors.get_json_data()
                errors.append(logger)
                continue

            ids = [x for x in import_entry.split("|") if x]
            entry_data = []
            for i in ids:
                entry = entry_lookup.get(i)
                journal_entries = {}
                if not entry:
                    logger["message"] = "Missing entry"
                    errors.append(logger)
                    continue
                
                import_entry_id = entry.get("id")
                import_entry_journal = entry.get("journal")
                import_entry_special = entry.get("special")
                import_entry_cashflow = entry.get("cashflow")
                import_entry_account = entry.get("account")
                import_entry_bank = entry.get("bank")
                import_entry_tax = entry.get("tax")
                import_entry_tax_subsidiary = entry.get("tax_subsidiary")
                import_entry_prior = entry.get("prior")
                import_entry_subsidiary = entry.get("subsidiary")
                import_entry_inventory = entry.get("inventory")
                import_entry_investment_property = entry.get("property")
                import_entry_property = entry.get("property")
                import_entry_intangible = entry.get("property")
                import_entry_bio = entry.get("property")
                import_entry_progress = entry.get("property")
                import_entry_others = entry.get("property")
                import_entry_prior_jev = entry.get("prior_jev")
                import_entry_particulars = entry.get("particulars")
                import_entry_debit = entry.get("debit")
                import_entry_credit = entry.get("credit")
                import_entry_debit_formula = entry.get("debit_formula")
                import_entry_credit_formula = entry.get("credit_formula")
                import_entry_remittance_id = entry.get("remittance_id")
                import_entry_remittance_type = entry.get("remittance_type")
                import_entry_remittance_number = entry.get("remittance_number")
                import_entry_remittance_name = entry.get("remittance_name")

                if not journal_id == import_entry_journal:
                    logger["message"] = "Journal of imported entry cannot be determined"
                    errors.append(logger)
                    continue

                if book == "collection":
                    if import_entry_remittance_type in ["col","dep"]:
                        isRem = "True"
                        entry_id = f"{import_rem_type}_{import_entry_id}"
                        rem_id = ""
                    else:
                        isRem = "False"
                        entry_id = f"row_{import_entry_id}"
                        rem_id = f"{import_rem_type}_{import_rem_id}"
                else:
                    isRem = ""
                    entry_id = f"row_{import_entry_id}"
                    rem_id = ""

                entry_special = fetchObject(import_entry_special,entity.specials,"token")
                if not entry_special:
                    if not isRem in ["True","true"]:
                        logger["message"] = "Special account is missing"
                        errors.append(logger)
                        continue
                entry_account = fetchObject(import_entry_account,entity.accounts)
                if not entry_account:
                    continue

                account_type = entry_account.account_type
                if account_type in ["adjunct","contra","contra_imp","contra_dep","contra_ada"]:
                    account_type = entry_account.account_parent.account_type

                if account_type == "bank":
                    entry_bank = fetchObject(import_entry_bank,entity.banks,"token")
                    journal_entries["bank_name"] = entry_bank
                    if not entry_bank:
                        logger["message"] = "Bank is missing"
                        errors.append(logger)
                        continue
                elif account_type == "tax":
                    entry_tax = fetchObject(import_entry_tax,entity.taxes,"token")
                    journal_entries["tax_name"] = entry_tax if entry_tax else ""
                    journal_entries["tax_subsidiary_name"] = import_entry_tax_subsidiary if import_entry_tax_subsidiary else ""
                    if not entry_tax or not import_entry_tax_subsidiary:
                        logger["message"] = "Tax information is missing"
                        errors.append(logger)
                        continue
                elif account_type in ["prior","policy"]:
                    entry_prior = fetchObject(import_entry_prior,entity.accounts,"token")
                    journal_entries["prior_name"] = entry_prior if entry_prior else ""
                    entry_prior_jev = fetchObject(import_entry_prior_jev,entity.journals,"token")
                    journal_entries["prior_jev"] = entry_prior_jev if entry_prior_jev else ""
                    if not entry_prior or not entry_prior_jev:
                        logger["message"] = "Prior entry is missing"
                        errors.append(logger)
                        continue
                elif account_type == "subsidiary":
                    control = fetchObject(import_entry_subsidiary,subsidiaries,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Subsidiary control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "inventory":
                    control = fetchObject(import_entry_inventory,inventories,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Inventory control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "property":
                    control = fetchObject(import_entry_property,properties,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Property control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "property_inv":
                    control = fetchObject(import_entry_investment_property,properties_inv,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Investment property control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "intangible":
                    control = fetchObject(import_entry_intangible,intangibles,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Intangible control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "bio":
                    control = fetchObject(import_entry_bio,bioassets,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Biological assets control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "progress":
                    control = fetchObject(import_entry_progress,progress,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Construction progress control is missing"
                        errors.append(logger)
                        continue
                elif account_type == "others":
                    control = fetchObject(import_entry_others,others,"token")
                    control_type = ""
                    control_particulars = import_entry_particulars
                    control_quantity = ""
                    journal_entries["control_name"] = control if control else ""
                    journal_entries["control_type"] = control_type
                    journal_entries["control_particulars"] = control_particulars
                    journal_entries["control_quantity"] = control_quantity
                    if not control:
                        logger["message"] = "Other assets control is missing"
                        errors.append(logger)
                        continue

                journal_entries["id"] = entry_id
                journal_entries["special"] = entry_special
                journal_entries["account"] = entry_account.token
                journal_entries["cashflow"] = fetchObject(import_entry_cashflow,entity.cashflows,"token")
                journal_entries["debitFormula"] = import_entry_debit_formula
                journal_entries["debit"] = import_entry_debit
                journal_entries["creditFormula"] = import_entry_credit_formula
                journal_entries["credit"] = import_entry_credit
                journal_entries["isRem"] = isRem
                journal_entries["rem_id"] = rem_id
                journal_entries["rem_rem"] = import_entry_remittance_type
                journal_entries["rem_type"] = ""
                journal_entries["rem_name"] = import_entry_remittance_name
                journal_entries["rem_number"] = import_entry_remittance_number

                entry_data.append(journal_entries)

            data["form"] = journal_row
            data["form_budget"] = journal_budget
            data["entries"] = entry_data

            result = transaction_save_helper(request,entity,None,data,True)
            if result is not None:
                raise Exception(result)
            
            # passed.append(journal_id)
        except Exception as e:
            logger["message"] = str(e)
            errors.append(logger)
            continue
    return passed, errors


@csrf_protect
@login_required
@rate_limit("ALL", "60/m")
def transaction_bulk_check(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    existing = list(entity.journals.annotate(journal_year=ExtractYear("journal_date")).values("journal_import", "journal_year"))
    return JsonResponse({"existing": list(existing)})


def check_helper_v6(request,entity,data):
    
    (books, funds, specials, banks, taxes, accounts, cumulative,
    accounts_cash, accounts_bank, accounts_prior, accounts_policy,
    cashflows, transactions, names, journals, subsidiaries,
    inventories, properties, properties_inv, intangibles, bioassets,
    progress, others, groups, budgets, periods, cutoffs
    ) = getList(request,entity,["books","funds","specials","banks","taxes",
                                "accounts","accounts_cash","accounts_bank","accounts_prior","accounts_policy","cashflows","transactions","names","journals"])
    

    journal_data = data.get("journal", {})
    remittance_data = data.get("remittances", [])
    entry_data = data.get("entries", [])
    journal_type = journal_data.get("type")


    j_date = journal_data.get("date")
    j_fund = journal_data.get("fund")
    match journal_type:
        case "general" | "liquidation" | "cash":
            j_book = journal_data.get("type")
            book_type = "regular"
        case "beginning":
            books = []
            other_books = [
                ("beginning", "Beginning Balance"),
            ]
            for book_type, book_label in other_books:
                books.append({
                    "token": book_type,
                    "label": book_label,
                })
            j_book = journal_data.get("type")
            book_type = "beginning"
        case "collection":
            books = []
            other_books = [
                ("collection", "Collections and Deposits"),
            ]
            for book_type, book_label in other_books:
                books.append({
                    "token": book_type,
                    "label": book_label,
                })
            j_book = journal_data.get("type")
            book_type = "collection"
        case _:
            journal_type = fetchObject(journal_data.get("type"),entity,"token") 
            j_book = journal_type if journal_type else journal_data.get("type")
            book_type = "regular"
    j_jev = journal_data.get("jev")
    j_ref = journal_data.get("ref")
    j_check = journal_data.get("check")
    j_obr = journal_data.get("obr")
    j_name = fetchObject(journal_data.get("name"),entity.names,"token")
    j_particulars = journal_data.get("particulars")
    j_transaction = fetchObject(journal_data.get("transaction"),entity.transactions,"token")
    j_office = fetchObject(journal_data.get("office"),entity.offices,"token")
    status = ""
    approver = None

    form_storage = {
        "date": str(j_date or ""),
        "fund": str(j_fund or ""),
        "book": j_book or "",
        "transaction": str(j_transaction or ""),
        "jev": j_jev or "",
        "ref": j_ref or "",
        "check": j_check or "",
        "obr": j_obr or "",
        "office": str(j_office or ""),
        "name": j_name or "",
        "particulars": j_particulars or "",
    }
    
    entries = entry_data
    entry_rows = []
    for e in entries:

        special = fetchObject(e["special"],entity.specials)
        special_token = special.token if special else ""
        account = fetchObject(e["account"],entity.accounts)
        account_token = account.token if account else ""
        account_type = account.token if account else ""

        if account_type == "cash":
            main = fetchObject(e["cashflow"],entity.cashflows,"token")
            control_main = main if main else ""
            control_sub = ""
        elif account_type == "bank":
            main = fetchObject(e["cashflow"],entity.cashflows,"token")
            control_main = main if main else ""
            sub = fetchObject(e["bank"],entity.banks,"token")
            control_sub = sub if sub else ""
        elif account_type == "tax":
            main = fetchObject(e["cashflow"],entity.cashflows,"token")
            control_main = main if main else ""
            sub = fetchObject(e["tax"],entity.taxes,"token")
            control_sub = sub if sub else ""
        elif account_type == "prior":
            main = fetchObject(e["prior"],entity.accounts,"token")
            control_main = main if main else ""
            sub = fetchObject(e["jev"],entity.journals,"token")
            control_sub = sub if sub else ""
        elif account_type == "policy":
            main = fetchObject(e["policy"],entity.accounts,"token")
            control_main = main if main else ""
            sub = fetchObject(e["jev"],entity.journals,"token")
            control_sub = sub if sub else ""
        else:
            main = fetchObject(e["cashflow"],entity.cashflows,"token")
            control_main = main if main else ""
            control_sub = ""


        rem_id = e["rem_id"]

        row = {
            "id": e["token"],

            "specialValue": str(special_token),
            "accountValue": str(account_token),

            "debitAmount": e["debit"],
            "debitFormula": "",

            "creditAmount": e["credit"],
            "creditFormula": "",

            "control_main":str(control_main),
            "control_sub": str(control_sub),

            "or_date": "",
            "or_description": "",
            "or_name": "",
            "or_number": "",
            "rem_id": rem_id,
            "rem_name": "",
            "rem_number": "",
        }
        
        if book_type == "collection":
            if e["rem_type"] == "dep" or e["rem_type"] == "col":
                row["isRem"] = True
                row["dataRem"] = e["rem_type"]
            else:
                row["isRem"] = False
                row["dataRem"] = ""
        else:
            row["isRem"] = ""
            row["dataRem"] = ""

        entry_rows.append(row)
    context = {
        "mode": "import",
        "token": journal_data.get("token"),
        "status": status,
        "approver": approver,
        "form_save": "",
        "form_view": "",
        "data_type": book_type,
        "book_type": book_type,
        "entry_rows_json": json.dumps(entry_rows),
        "form_storage_json": json.dumps(form_storage),
        "entity": entity,
        "funds": funds,
        "banks": banks,
        "specials": specials,
        "taxes": taxes,
        "accounts": accounts,
        "accounts_cash": accounts_cash,
        "accounts_bank": accounts_bank,
        "accounts_prior": accounts_prior,
        "accounts_policy": accounts_policy,
        "cashflows": cashflows,
        "transactions": transactions,
        "books": books,
        "names": names,
        "journals": journals,
        "year": now().year,
    }

    return context
    
def check_helper_v7(request,data):
    return