from .unified_functions_aux import makeToken,readToken
from ..common import CumulativeAccount
from ..models import Logs

def getListBooks(request,entity,type):
    value = []
    if type in ["regular","all","common"]:
        other_books = [
            ("general", "General Journal"),
            ("liquidation", "Liquidation Journal"),
            ("cash", "Cash Disbursement Journal"),
        ]
        for book_type, book_label in other_books:
            value.append({
                "token": book_type,
                "label": book_label,
            })

        bank_list = list(entity.banks.all())
        for i in bank_list: 
            token = i.token

            i.label = f"Check Disbursement Journal - {i.bank_code} {i.bank_name} | {i.bank_account_number} ({i.bank_description})"
            i.token = f"banks|{token}"
            value.append(i)

    if type in ["collection","all","common"]:
        other_books = [
            ("collection", "Collections and Deposits"),
        ]
        for book_type, book_label in other_books:
            value.append({
                "token": book_type,
                "label": book_label,
            })
    if type in ["beginning", "all"]:
        other_books = [
            ("beginning", "Beginning Balance"),
        ]
        for book_type, book_label in other_books:
            value.append({
                "token": book_type,
                "label": book_label,
            })
        pass
    return value

def getListFunds(request,entity):
    value =  entity.funds.all()
    return value

def getListSpecials(request,entity):
    value = entity.specials.all()
    return value

def getListGroups(request,entity):
    value = entity.groups.all()
    return value

def getListAccounts(request,entity):
    value = entity.accounts.all()
    for i in value:
        i.debit = 0
        i.credit = 0
        liquidity = ""
        if i.account_class in ["asset","liability"]:
            liquidity = i.account_class_sub if i.account_class_sub else "auto"
        i.liquid = liquidity
    return value

def getListCumulative(request,entity):
    c = entity.accounts.filter(account_type="cumulative").first()
    value = c if c else CumulativeAccount(request)
    return value

def getListBanks(request,entity):
    value = entity.banks.all()
    for i in value:
        i.control = {}
    return value

def getListTaxes(request,entity):
    value = entity.taxes.all()
    for i in value: 
        i.control = {}
    return value

def getListCashAccounts(request,entity):
    value = entity.accounts.filter(account_type="cash")
    return value

def getListBankAccounts(request,entity):
    value = entity.accounts.filter(account_type="bank")
    return value

def getListPriorAccounts(request,entity):
    value = entity.accounts.filter(account_nominal="nominal").exclude(account_type="prior")
    return value

def getListPolicyAccounts(request,entity):
    value = entity.accounts.all().exclude(account_type="policy")
    return value

def getListTransactions(request,entity):
    value = entity.transactions.all()
    return value

def getListOffices(request,entity):
    value = entity.offices.all()
    return value

def getListCashflows(request,entity):
    value = entity.cashflows.all()
    return value

class Accountable:
    def __init__(self,name):
        self.name = name
        self.token = None

class AccountableList(list):
    pass

def getListAccountableNames(request, entity):
    names = list(
        entity.fields.all().values_list("accountable", flat=True).order_by("accountable")
    )

    unique_names = dict.fromkeys(
        sorted((name.strip() for name in names if name and name.strip()), key=str.lower)
    )

    if len(unique_names) < len(names):
        unique_names["No Accountability"] = None

    if not unique_names:
        unique_names["No Accountability"] = None

    return AccountableList(Accountable(name) for name in unique_names)

class SetupList(list):
    pass

def getListNames(request,entity):
    names = list(
        entity.journals.all().values_list("journal_name", flat=True)
    )
    
    names += list(
        entity.entries.all().values_list("entry_tax_name", flat=True)
    )

    return SetupList(dict.fromkeys(
        sorted(
            (name.replace("\ufffd", "?").strip() for name in names if name and name.strip()),
            key=str.lower
        )
        # sorted((name.strip() for name in names if name and name.strip()), key=str.lower)
    ))

class SetupTaxList(list):
    pass

def getListTaxNames(request,entity):
    names = list(
        entity.entries.all().values_list("entry_tax_name", flat=True)
    )

    return SetupTaxList(dict.fromkeys(
        sorted(
            (name.replace("\ufffd", "?").strip() for name in names if name and name.strip()),
            key=str.lower
        )
        # sorted((name.strip() for name in names if name and name.strip()), key=str.lower)
    ))

def getListJournals(request,entity):
    value = entity.journals.all()
    return value

def getListFieldAccounts(request,entity):
    value = entity.accounts.filter(account_type__in=["subsidiary","inventory","property","property_inv","intangible","bio","progress","others"])
    for i in value:
        if i.account_type == "subsidiary":
            i.account_label = "Subsidiary"
        elif i.account_type == "inventory":
            i.account_label = "Inventory"
        elif i.account_type == "property":
            i.account_label = "Property"
        elif i.account_type == "property_inv":
            i.account_label = "Investment Property"
        elif i.account_type == "intangible":
            i.account_label = "Intangible Assets"
        elif i.account_type == "bio":
            i.account_label = "Biological Assets"
        elif i.account_type == "progress":
            i.account_label = "Construction in Progress"
        elif i.account_type == "others":
            i.account_label = "Other Assets"

    return value

def getListSubsidiaries(request,entity):
    value = entity.fields.filter(account__account_type="subsidiary")
    return value

def getListInventories(request,entity):
    value = entity.fields.filter(account__account_type="inventory")
    return value

def getListProperties(request,entity):
    value = entity.fields.filter(account__account_type="property")
    return value

def getListInvestmentProperties(request,entity):
    value = entity.fields.filter(account__account_type="property_inv")
    return value

def getListIntangibles(request,entity):
    value = entity.fields.filter(account__account_type="intangible")
    return value

def getListBioassets(request,entity):
    value = entity.fields.filter(account__account_type="bio")
    return value

def getListProgress(request,entity):
    value = entity.fields.filter(account__account_type="progress")
    return value

def getListOthersAssets(request,entity):
    value = entity.fields.filter(account__account_type="others")
    return value

def getListGroupsUsed(request,entity):
    value = entity.groups.filter(accounts__isnull=False).distinct()
    return value

def getListBudgets(request,entity):
    value = entity.budgets.filter(budget_type="budget")
    return value

def getListAttachments(request,entity):
    value = entity.documents.all()
    return value

def getListForms(request,entity):
    value = entity.reports.filter(form_type="main")
    return value

def getListPeriods(request,entity):
    value = entity.periods
    for i in value:
        i["token"] = makeToken(request,str(i["year"]))
    if value:
        value = value[::-1]
    return value

def getListCutoffs(request,entity):
    value = entity.cutoffs_all
    for i in value:
        i["token"] = makeToken(request,str(i["date"]))
    if value:
        value = value[::-1]
    return value

def getListLogs(request,entity):
    if entity:
        value = entity.logs.all()
    else:
        value = Logs.objects.exclude(entity__isnull=False)
    return value

def getList(request,entity,listed):
    books = funds = specials = banks = taxes = accounts = cumulative = None
    accounts_cash = accounts_bank = accounts_prior = accounts_policy = cashflows = transactions = names = journals = None
    subsidiaries = inventories = properties = properties_inv = intangibles = bioassets = progress = others = None
    groups = budgets = None
    periods = cutoffs = None

    if listed:
        if "books_regular" in listed:
            books = getListBooks(request,entity,"regular")
        if "books_collection" in listed:
            books = getListBooks(request,entity,"collection")
        if "books_beginning" in listed:
            books = getListBooks(request,entity,"beginning")
        if "books" in listed:
            books = getListBooks(request,entity,"all")
        if "funds" in listed:
            funds = getListFunds(request,entity)
        if "specials" in listed:
            specials = getListSpecials(request,entity)
        if "banks" in listed:
            banks = getListBanks(request,entity)
        if "taxes" in listed:
            taxes = getListTaxes(request,entity)
        if "accounts" in listed:
            accounts = getListAccounts(request,entity)
        if "cumulative" in listed:
            cumulative = getListCumulative(request,entity)
        if "accounts_cash" in listed:
            accounts_cash = getListCashAccounts(request,entity)
        if "accounts_bank" in listed:
            accounts_bank = getListBankAccounts(request,entity)
        if "accounts_prior" in listed:
            accounts_prior = getListPriorAccounts(request,entity)
        if "accounts_policy" in listed:
            accounts_policy = getListPolicyAccounts(request,entity)
        if "cashflows" in listed:
            cashflows = getListCashflows(request,entity)
        if "transactions" in listed:
            transactions = getListTransactions(request,entity)
        if "names" in listed:
            names = getListNames(request,entity)
        if "journals" in listed:
            journals = getListJournals(request,entity)
        if "subsidiaries" in listed:
            subsidiaries = getListSubsidiaries(request,entity)
        if "inventories" in listed:
            inventories = getListInventories(request,entity)
        if "properties" in listed:
            properties = getListProperties(request,entity)
        if "properties_inv" in listed:
            properties_inv = getListInvestmentProperties(request,entity)
        if "intangibles" in listed:
            intangibles = getListIntangibles(request,entity)
        if "bioassets" in listed:
            bioassets = getListBioassets(request,entity)
        if "progress" in listed:
            progress = getListProgress(request,entity)
        if "others" in listed:
            others = getListOthersAssets(request,entity)
        if "groups" in listed:
            groups = getListGroupsUsed(request,entity)
        if "budgets" in listed:
            budgets = getListBudgets(request,entity)
        if "periods" in listed:
            periods = getListPeriods(request,entity)
        if "cutoffs" in listed:
            cutoffs = getListCutoffs(request,entity)
        

    return books,funds,specials,banks,taxes,accounts,cumulative,accounts_cash,accounts_bank,accounts_prior,accounts_policy,cashflows,transactions,names,journals,subsidiaries,inventories,properties,properties_inv,intangibles,bioassets,progress,others,groups,budgets,periods,cutoffs