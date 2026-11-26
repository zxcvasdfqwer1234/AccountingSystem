from datetime import datetime,timedelta,date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.signing import TimestampSigner, BadSignature, Signer
from django.db import connection
from django.db.models import Case, When, Value, IntegerField
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404,redirect
from django.urls import reverse
from hashids import Hashids
from ..models import Entity,Entity_permission,ENTITY_PERMISSIONS,MAIN_PERMISSIONS
from ..common import NonCashflowItem,InternalCashflowItem,CumulativeAccount,SuspenseAccount
import re
import uuid

ACCOUNTS = {
    "suspense_cumulative": lambda request: CumulativeAccount(request),
    "suspense_account": lambda request: SuspenseAccount(request),
}

CASHFLOWS = {
    "non_cashflow": lambda request: NonCashflowItem(request),
    "internal_cashflow": lambda request: InternalCashflowItem(request),
}

def sessionGroupConcat():
    if connection.vendor=="mysql":
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION group_concat_max_len = 1000000")

def fetchObject(token: str, entity, column: str = "", request=None):
    try:
        if not token or str(token).lower() == "none":
            return None

        token_str = str(token)

        obj = None

        if "|" in token_str:
            related,uuid_str = token_str.split("|",1)

            if not related or str(related).lower() == "none":
                return None

            if not uuid_str or str(uuid_str).lower() == "none":
                return None
    
            if related == "cashflows" and uuid_str in CASHFLOWS:
                obj =  CASHFLOWS[uuid_str](request)
            elif related == "accounts" and uuid_str in ACCOUNTS:
                obj =  ACCOUNTS[uuid_str](request)
            else:
                uuid_obj = uuid.UUID(uuid_str)
                relation = getattr(entity, related.lower(), None)
                if relation is None:
                    return None
                obj = get_object_or_404(relation,token=uuid_obj)
        else:
            if entity is None:
                return None
            uuid_obj = uuid.UUID(token_str)
            obj = get_object_or_404(entity,token=uuid_obj)

        if column:
            if column == "token":
                val = getattr(obj, column, None)
                return str(val) if val is not None else None
            else:
                return getattr(obj, column, None)
                           
        return obj
    
    except Exception:
        return None

SALT_KEY = settings.SALT_KEY
hashids = Hashids(salt=SALT_KEY, min_length=8)
signer = TimestampSigner()

def _get_session_salt(request) -> str:
    if not request.session.session_key:
        request.session.save()

    return request.session.session_key


def makeToken(request, value) -> str:
    if not value:
        return None
    salt = _get_session_salt(request)

    if isinstance(value, int):
        normalized = str(value)
    elif isinstance(value, str):
        normalized = value
    else:
        raise ValueError("Unsupported type")

    hashids = Hashids(salt=salt, min_length=8)
    signer = Signer(salt=salt)

    obfuscated = hashids.encode(*[ord(c) for c in normalized])
    return signer.sign(obfuscated)


def readToken(request, token: str):
    if not token:
        return None
    salt = _get_session_salt(request)

    hashids = Hashids(salt=salt, min_length=8)
    signer = Signer(salt=salt)

    try:
        obfuscated = signer.unsign(token)
        nums = hashids.decode(obfuscated)

        if not nums:
            raise ValueError("Invalid token")

        decoded_str = ''.join(chr(n) for n in nums)

        if decoded_str.isdigit():
            return int(decoded_str)

        return decoded_str

    except BadSignature:
        raise ValueError("Invalid token")


ENTITY_CODES = {perm["type"] for perm in ENTITY_PERMISSIONS}
MAIN_CODES = {perm["type"] for perm in MAIN_PERMISSIONS}

def permCheck(request, code, mode=None, redirect_url="dashboard", entity=None, api=False):
    if request.user.is_superuser:
        return True
    
    if code in MAIN_CODES:
        if getattr(request.perm, code, False):
            return True
        
    if code in ENTITY_CODES:
        if code == "entity_view" and entity:
            if request.perm.can_entity_view(Entity.objects.get(token=entity)):
                return True
            
        if getattr(request.perm, code, False):
            return True
        
    if not api:
        if mode == "json":
            return JsonResponse({
                "status": "error",
                "message": "You have no permission to perform this action"
            })

        return redirect(reverse(redirect_url))
    return False

def updateBreadcrumbs(request, label, url=None, reset=False):
    tab_id = (
        request.headers.get("X-Tab-ID")
        or request.GET.get("tab_id")
        or request.POST.get("tab_id")
        or "default"
    )

    all_breadcrumbs = request.session.get("breadcrumbs")

    if not isinstance(all_breadcrumbs, dict):
        all_breadcrumbs = {}

    if reset or tab_id not in all_breadcrumbs:

        home_label = (
            "Home ( " + request.entity.name + " ) "
            if hasattr(request, "entity") and request.entity
            else "Home"
        )

        all_breadcrumbs[tab_id] = [
            {
                "label": home_label,
                "url": reverse("dashboard")
            }
        ]

        request.session["breadcrumbs"] = all_breadcrumbs
        request.session.modified = True

        return all_breadcrumbs[tab_id]

    breadcrumbs = all_breadcrumbs[tab_id]

    for i, b in enumerate(breadcrumbs):
        if b["label"] == label:

            all_breadcrumbs[tab_id] = breadcrumbs[:i + 1]

            request.session["breadcrumbs"] = all_breadcrumbs
            request.session.modified = True

            return all_breadcrumbs[tab_id]

    breadcrumbs.append({
        "label": label,
        "url": url
    })

    all_breadcrumbs[tab_id] = breadcrumbs

    request.session["breadcrumbs"] = all_breadcrumbs
    request.session.modified = True

    return breadcrumbs

def getClientIP(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def resolveEntity(request,api=False):
    token = request.session.get("entity_token")
    entity = fetchObject(token,Entity.objects)
    if api:
        return entity
    if not entity:
        messages.error(request, "Invalid entity in session or no entity selected")
        return None, redirect("dashboard")
    return entity, None

def parseDate(value):
    try:
        if isinstance(value, (datetime, date)):
            return value.strftime("%Y-%m-%d")
        
        formats = [
            "%m/%d/%Y",  # 04/01/2026
            "%Y-%m-%d",  # 2026-04-01
            "%d/%m/%Y",  # 01/04/2026
        ]

        for fmt in formats:
            try:
                return datetime.strptime(value, fmt).date().strftime("%Y-%m-%d")
            except ValueError:
                continue
        return None
    except Exception:
        return None

def resolveValue(mapping, raw):
    if raw == "":
        return raw

    mapped = mapping.get("2", {}).get(raw) or mapping.get(2, {}).get(raw)

    if mapped:
        return mapped

    return raw

def getLockedDate(entity):
    locked = entity.settings.filter(settings_id="settings_date_locked").first()
    return parseDate(locked.settings_value) if locked else None

def allowedModification(request,entity,journal,jDate):
    locked = getLockedDate(entity)
    p_checked = permCheck(request, "bypass_locked_date", mode="json")
    message_a = f"No modification of transactions dated on or before {locked}."
    message_b = f"No addition of transactions dated on or before {locked}."
    if locked:
        cDate = None
        if journal:
            if journal.journal_type == "beginning":
                cDate = "beginning"
            else:
                cDate = journal.journal_date

        if cDate == "beginning":
            if p_checked is not True:
                return message_a
            
        cDate = parseDate(cDate)
        if cDate:
            if cDate <= locked:
                if p_checked is not True:
                    return message_a
            
        if jDate == "beginning":
            if p_checked is not True:
                return message_b
            
        jDate = parseDate(jDate)
        if jDate:      
            if jDate <= locked:
                if p_checked is not True:
                    return message_b

    return True

def getPermittedEntities(request):
    user = request.user
    if user.is_superuser:
        entities = Entity.objects.all()
    else:
        entities = Entity.objects.filter(pk__in=Entity_permission.objects.filter(profile=user.profile, code="entity_view").values_list("entity_id", flat=True))

    if request.entity:
        entities = entities.order_by(
            Case(
                When(pk=request.entity.pk, then=Value(0)),
                default=Value(1),
                output_field=IntegerField()
            ),"name"
        )
    return entities

def getSub(type,sub):
    value = None
    try:
        value = sub[type]
        return value
    except Exception:
        return None

def getReportDate(request,cutoff):
    try:
        report_cutoff = readToken(request,cutoff)
        dt = datetime.strptime(report_cutoff, "%Y-%m-%d")
        value = dt.strftime("%B %d, %Y") 
        return value
    except Exception:
        return None
    
def getReportDate2(request,entity,period):
    report_date = ""
    period_start = None
    period_end = None 

    if period:
        for p in entity.periods:
            if str(p["year"]) == str(period):
                last_period = p
                period_start = last_period["start"]
                period_end = last_period["end"]
                break
    else:
        if entity.periods:
            last_period = entity.periods[-1]
            period_start = last_period["start"]
            period_end = last_period["end"]

    for c in entity.cutoffs_all:
        if not (period_start <= c["date"] <= period_end):
            continue
        report_date = c["date"]
        if c.get("last"):
            break
    try:
        report_cutoff = readToken(request,report_date)
        dt = datetime.strptime(report_cutoff, "%Y-%m-%d")
        value = dt.strftime("%B %d, %Y") 
        return value
    except Exception:
        return ""
    
def getReportDate3(request,cutoff):
    try:
        dt = datetime.strptime(cutoff, "%Y-%m-%d")
        value = dt.strftime("%B %d, %Y") 
        return value
    except Exception:
        return None

def getCutoffPeriod(request,entity,cutoff):
    if cutoff:
        period = int(cutoff[:4])

        for i in entity.periods:
            if i["year"] == period:
                return i["year"]
    return None

def getCutoffCurrentPreviousPeriod(request,entity,cutoff):
    current_cutoff = None
    previous_cutoff = None
    if cutoff:
        try:
            cutoff = readToken(request,cutoff)
            current_cutoff = datetime.strptime(cutoff,"%Y-%m-%d").date()
            previous_cutoff = current_cutoff.replace(year=current_cutoff.year - 1)
        except Exception:
            current_cutoff = None
            previous_cutoff = None
            cutoff = None

    return current_cutoff,previous_cutoff,cutoff

def getCutoffRange(request,entity,range,start):
    range_end = None
    range_start = None
    if range:
        try:
            for c in entity.cutoffs_all:
                if c["date"] == datetime.strptime(range, "%Y-%m-%d").date():
                    range_start = start
                    range_end = c["date"]
                    break
                start = c["date"] + timedelta(days=1)
            return range_start, range_end
        except Exception:
            pass
    return None,None

def getCutoffRange2(request,entity,cutoff):
    range_end = None
    range_start = None
    if cutoff:
        try:
            period=int(cutoff[:4])
            start = None
            for i in entity.periods:
                if i["year"] == period:
                    start = i["start"]
                    break
            cutoff = datetime.strptime(cutoff, "%Y-%m-%d").date()
            for c in entity.cutoffs_all:
                if c["date"] == cutoff:
                    range_start = start
                    range_end = c["date"]
                    break
                start = c["date"] + timedelta(days=1)
            return range_start, range_end
        except Exception:
            pass
    return None,None

def getPeriodCutoff(request,entity,period):
    cutoffs = []
    if period:
        try:
            for c in entity.cutoffs_all:
                if c["date"] >= period["start"] and c["date"] <= period["end"]:
                    cutoffs.append(c["date"])

        except Exception:
            pass

    return cutoffs

def getPeriodRange(request,entity,period):
    period_start = None
    period_end = None 
    last_period = None
    if period:
        for p in entity.periods:
            if str(p["year"]) == str(period):
                last_period = p
                period_start = last_period["start"]
                period_end = last_period["end"]
                break
    else:
        if entity.periods:
            last_period = entity.periods[-1]
            period_start = last_period["start"]
            period_end = last_period["end"]

    return last_period, period_start, period_end

def getJournalPeriod(request,entity,journal):
    if journal:
        date = journal.journal_date
        if date:
            period = date.year

            for i in entity.periods:
                if i["year"] == period:
                    return i["year"]
    return None

def getPriorPrior2CurrentPeriod(request,entity,period):
    period_start = None
    period_end = None 
    last_period = None
    previous_period = None
    previous_2_period = None
    if period:
        i = 0
        for p in entity.periods:
            i += 1
            if str(p["year"]) == str(period):
                last_period = p
                period_start = last_period["start"]
                period_end = last_period["end"]

                if i > 1:
                    previous_period = entity.periods[i - 2]

                if i > 2:
                    previous_2_period = entity.periods[i - 3]
                break
    else:
        if entity.periods:
            last_period = entity.periods[-1]
            period_start = last_period["start"]
            period_end = last_period["end"]

            if len(entity.periods) > 1:
                previous_period = entity.periods[-2]

            if len(entity.periods) > 2:
                previous_2_period = entity.periods[-3]

    return period_start, period_end, last_period, previous_period, previous_2_period

def getJournalLabel(request,entity,type):
    match type:
        case "general": value = "General Journal"
        case "liquidation": value = "Liquidation Journal"
        case "beginning": value = "Beginning Entries"
        case "collection": value = "Collections and Deposits"
        case "cash": value = "Cash Disbursement Journal"
        case _:
            bank = fetchObject(type,entity)
            value = "Check Disbursement Journal " + " (" + str(bank.bank_code) + " - " + str(bank.bank_name) + ")" if bank else "Check Disbursement Journal"
    return value

def getFundLabel(request,entity,fund):
    fund_ = fetchObject(fund,entity.funds)
    value = str(fund_.fund_code) + " " + str(fund_.fund_name) if fund_ else ""
    return value

def getGETRequest(request,entity,item):
    value = None
    match item:
        case "report":
            value = request.GET.get("report")
        case "reload":
            value = request.GET.get("reload")
        case "token":
            value = request.GET.get("token")
        case "entry":
            value = request.GET.get("entry")
        case "mode":
            value = request.GET.get("mode")
        case "status":
            value = request.GET.get("status")
        case "cash":
            value = request.GET.get("cash")
        case "period":
            value = request.GET.get("period")
        case "page_size_search": 
            value = request.GET.get("page_size", 20)
        case "page_number_search":
            value = request.GET.get("page", 1)
        case "fund_search":
            value = request.GET.get("fund", [])
        case "date_from_search":
            value = request.GET.get("date_from")
        case "date_to_search":
            value = request.GET.get("date_to")
        case "type_search":
            value = request.GET.get("type", [])
        case "jev_search":
            value = request.GET.get("jev", [])
        case "check_search":
            value = request.GET.get("check", [])
        case "name_search":
            value = request.GET.get("name", [])
        case "particulars_search":
            value = request.GET.get("particulars", [])

    return value
    
def getPOSTRequest(request,entity,item):
    value = None
    match item:
        case "data":
            pass
        case "token":
            value = request.POST.get("token")
        case "reload":
            value = request.POST.get("reload")
    return value

def safeGet(row, idx):
    return row[idx] if idx < len(row) else ""   

def decimalGet(num):
    try:
        value = re.sub(r"[^0-9.-]", "", str(num))
        return Decimal(value or "0").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        # return Decimal(value or "0")
    except Exception:
        return Decimal("0")

