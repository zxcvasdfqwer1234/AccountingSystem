from datetime import datetime
from decimal import Decimal
from django.db.models import Q, Sum, Count
from django.http import HttpResponse
from ..models import User
from ..common import NonCashflowItem,InternalCashflowItem,CollectionCashflowItem,UndetermineCashflow
from .unified_functions_aux import updateBreadcrumbs,permCheck,fetchObject,readToken,makeToken,resolveEntity
   
class MainInfo:
    def __init__(self, entity):
        self.entity = entity
    def get_info(self):
        def get_setting_value(key):
            obj = self.entity.settings.filter(settings_id=key).first()
            return obj.settings_value if obj else ""
        return {
            "name": get_setting_value("settings_name"),
            "address_1": get_setting_value("settings_address_1"),
            "address_2": get_setting_value("settings_address_2"),
            "address_3": get_setting_value("settings_address_3"),
            "address_4": get_setting_value("settings_address_4"),
            "signatory": get_setting_value("settings_signatory"),
            "signatory_position": get_setting_value("settings_signatory_position"),
            "logo_left": get_setting_value("settings_logo_1"),
            "logo_right": get_setting_value("settings_logo_2"),
            "inventory_system": get_setting_value("settings_inventory_system"),
            "asset": get_setting_value("string_asset"),
            "liability": get_setting_value("string_liability"),
            "equity": get_setting_value("string_equity"),
            "pl": get_setting_value("string_pl"),
            "oci": get_setting_value("string_oci"),
            "operating": get_setting_value("string_operating"),
            "investing": get_setting_value("string_investing"),
            "financing": get_setting_value("string_financing"),
            "position": get_setting_value("string_report_position"),
            "performance": get_setting_value("string_report_performance"),
            "equity": get_setting_value("string_report_equity"),
            "cashflow": get_setting_value("string_report_cashflow"),
            "notes": get_setting_value("string_report_notes"),
            "jev": get_setting_value("string_report_jev"),
            "journal": get_setting_value("string_report_journal"),
            "ledger": get_setting_value("string_report_ledger"),
            "subsidiary": get_setting_value("string_report_subsidiary"),
            "tax": get_setting_value("string_report_tax"),
            "inventory": get_setting_value("string_report_inventory"),
            "property": get_setting_value("string_report_property"),
            "property_inv": get_setting_value("string_report_property_inv"),
            "intangible": get_setting_value("string_report_intangible"),
            "bio": get_setting_value("string_report_bio"),
            "progress": get_setting_value("string_report_progress"),
            "others": get_setting_value("string_report_others"),
            "accountable": get_setting_value("string_report_accountable"),
            "bank_recon": get_setting_value("string_report_bank_recon"),
            "tb": get_setting_value("string_report_tb"),
            "performance_prefix": get_setting_value("string_report_performance_prefix"),
            "equity_prefix": get_setting_value("string_report_equity_prefix"),
            "cashflow_prefix": get_setting_value("string_report_cashflow_prefix"),
            "notes_prefix": get_setting_value("string_report_notes_prefix"),
            "journal_prefix": get_setting_value("string_report_journal_prefix"),
            "ledger_p_prefix": get_setting_value("string_report_ledger_prefix_p"),
            "ledger_n_prefix": get_setting_value("string_report_ledger_prefix_n"),
            "subsidiary_prefix": get_setting_value("string_report_subsidiary_prefix"),
            "tax_prefix": get_setting_value("string_report_tax_prefix"),
            "inventory_prefix": get_setting_value("string_report_inventory_prefix"),
            "property_prefix": get_setting_value("string_report_property_prefix"),
            "property_inv_prefix": get_setting_value("string_report_property_inv_prefix"),
            "intangible_prefix": get_setting_value("string_report_intangible_prefix"),
            "bio_prefix": get_setting_value("string_report_bio_prefix"),
            "progress_prefix": get_setting_value("string_report_progress_prefix"),
            "others_prefix": get_setting_value("string_report_others_prefix"),
            "accountable_prefix": get_setting_value("string_report_accountable_prefix"),
            "bank_recon_prefix": get_setting_value("string_report_bank_recon_prefix"),
            "tb_prefix": get_setting_value("string_report_tb_prefix"),
            "crj_col_d1": get_setting_value("journal_columnDebit_CRJ_col"),
            "crj_col_c1": get_setting_value("journal_columnCredit1_CRJ_col"),
            "crj_col_c2": get_setting_value("journal_columnCredit2_CRJ_col"),
            "crj_col_c3": get_setting_value("journal_columnCredit3_CRJ_col"),
            "crj_dep_d1": get_setting_value("journal_columnDebit_CRJ_dep"),
            "crj_dep_c1": get_setting_value("journal_columnCredit_CRJ_dep"),
            "crj_col_d1_s": get_setting_value("journal_columnDebit_CRJ_col_s"),
            "crj_col_c1_s": get_setting_value("journal_columnCredit1_CRJ_col_s"),
            "crj_col_c2_s": get_setting_value("journal_columnCredit2_CRJ_col_s"),
            "crj_col_c3_s": get_setting_value("journal_columnCredit3_CRJ_col_s"),
            "crj_dep_d1_s": get_setting_value("journal_columnDebit_CRJ_dep_s"),
            "crj_dep_c1_s": get_setting_value("journal_columnCredit_CRJ_dep_s"),
            "crj_col_d1_b": get_setting_value("journal_columnDebit_CRJ_col_c"),
            "crj_col_c1_b": get_setting_value("journal_columnCredit1_CRJ_col_c"),
            "crj_col_c2_b": get_setting_value("journal_columnCredit2_CRJ_col_c"),
            "crj_col_c3_b": get_setting_value("journal_columnCredit3_CRJ_col_c"),
            "crj_dep_d1_b": get_setting_value("journal_columnDebit_CRJ_dep_c"),
            "crj_dep_c1_b": get_setting_value("journal_columnCredit_CRJ_dep_c"),
            "cdj_c1": get_setting_value("journal_columnCredit1_CDJ"),
            "cdj_c2": get_setting_value("journal_columnCredit2_CDJ"),
            "cdj_d1": get_setting_value("journal_columnDebit1_CDJ"),
            "cdj_d2": get_setting_value("journal_columnDebit2_CDJ"),
            "cdj_d3": get_setting_value("journal_columnDebit3_CDJ"),
            "cdj_d4": get_setting_value("journal_columnDebit4_CDJ"),
            "cdj_c1_s": get_setting_value("journal_columnCredit1_CDJ_s"),
            "cdj_c2_s": get_setting_value("journal_columnCredit2_CDJ_s"),
            "cdj_d1_s": get_setting_value("journal_columnDebit1_CDJ_s"),
            "cdj_d2_s": get_setting_value("journal_columnDebit2_CDJ_s"),
            "cdj_d3_s": get_setting_value("journal_columnDebit3_CDJ_s"),
            "cdj_d4_s": get_setting_value("journal_columnDebit4_CDJ_s"),
            "cdj_c1_b": get_setting_value("journal_columnCredit1_CDJ_c"),
            "cdj_c2_b": get_setting_value("journal_columnCredit2_CDJ_c"),
            "cdj_d1_b": get_setting_value("journal_columnDebit1_CDJ_c"),
            "cdj_d2_b": get_setting_value("journal_columnDebit2_CDJ_c"),
            "cdj_d3_b": get_setting_value("journal_columnDebit3_CDJ_c"),
            "cdj_d4_b": get_setting_value("journal_columnDebit4_CDJ_c"),
            "ckdj_c1": get_setting_value("journal_columnCredit1_CKDJ"),
            "ckdj_c2": get_setting_value("journal_columnCredit2_CKDJ"),
            "ckdj_d1": get_setting_value("journal_columnDebit1_CKDJ"),
            "ckdj_d2": get_setting_value("journal_columnDebit2_CKDJ"),
            "ckdj_d3": get_setting_value("journal_columnDebit3_CKDJ"),
            "ckdj_d4": get_setting_value("journal_columnDebit4_CKDJ"),
            "ckdj_c1_s": get_setting_value("journal_columnCredit1_CKDJ_s"),
            "ckdj_c2_s": get_setting_value("journal_columnCredit2_CKDJ_s"),
            "ckdj_d1_s": get_setting_value("journal_columnDebit1_CKDJ_s"),
            "ckdj_d2_s": get_setting_value("journal_columnDebit2_CKDJ_s"),
            "ckdj_d3_s": get_setting_value("journal_columnDebit3_CKDJ_s"),
            "ckdj_d4_s": get_setting_value("journal_columnDebit4_CKDJ_s"),
            "ckdj_c1_b": get_setting_value("journal_columnCredit1_CKDJ_c"),
            "ckdj_c2_b": get_setting_value("journal_columnCredit2_CKDJ_c"),
            "ckdj_d1_b": get_setting_value("journal_columnDebit1_CKDJ_c"),
            "ckdj_d2_b": get_setting_value("journal_columnDebit2_CKDJ_c"),
            "ckdj_d3_b": get_setting_value("journal_columnDebit3_CKDJ_c"),
            "ckdj_d4_b": get_setting_value("journal_columnDebit4_CKDJ_c"),
            "lj_c1": get_setting_value("journal_columnCredit1_LJ"),
            "lj_c2": get_setting_value("journal_columnCredit2_LJ"),
            "lj_d1": get_setting_value("journal_columnDebit1_LJ"),
            "lj_d2": get_setting_value("journal_columnDebit2_LJ"),
            "lj_d3": get_setting_value("journal_columnDebit3_LJ"),
            "lj_d4": get_setting_value("journal_columnDebit4_LJ"),
            "lj_c1_s": get_setting_value("journal_columnCredit1_LJ_s"),
            "lj_c2_s": get_setting_value("journal_columnCredit2_LJ_s"),
            "lj_d1_s": get_setting_value("journal_columnDebit1_LJ_s"),
            "lj_d2_s": get_setting_value("journal_columnDebit2_LJ_s"),
            "lj_d3_s": get_setting_value("journal_columnDebit3_LJ_s"),
            "lj_d4_s": get_setting_value("journal_columnDebit4_LJ_s"),
            "lj_c1_b": get_setting_value("journal_columnCredit1_LJ_c"),
            "lj_c2_b": get_setting_value("journal_columnCredit2_LJ_c"),
            "lj_d1_b": get_setting_value("journal_columnDebit1_LJ_c"),
            "lj_d2_b": get_setting_value("journal_columnDebit2_LJ_c"),
            "lj_d3_b": get_setting_value("journal_columnDebit3_LJ_c"),
            "lj_d4_b": get_setting_value("journal_columnDebit4_LJ_c"),
        }
    def get_info_request(self,request):
        return {
            "preparer": request.user.profile.fullname,
            "position": request.user.profile.position
        }
    
class JournalInfo:
    def __init__(self, entity):
        self.entity = entity

    def get_date(self, journal):
        if journal.journal_type == "beginning":
            try:
                start_date = self.entity.settings.filter(settings_id="settings_accounting_start").first().settings_value
                start_date = datetime.strptime(start_date,"%Y-%m-%d").date()
            except Exception:
                try:
                    start_date = self.entity.periods[0]["start"]
                except Exception:
                    start_date = None
            return {
                "date": start_date,
                "type": journal.journal_type,
            }
        else:
            return {
                "date": journal.journal_date,
                "type": journal.journal_type,
            }


    def get_info(self, journal):
        try:
            creator_position = User.objects.filter(id=journal.journal_creator_id).first().profile.position
        except Exception:
            creator_position = ""

        if journal.journal_approved_status == "approved":
            approver = journal.journal_approver
            approved_date = journal.journal_approved_date
            try:
                approver_position = User.objects.filter(id=journal.journal_approver_id).first().profile.position
            except Exception:
                approver_position = ""
        else:
            approver = ""
            approved_date = ""
            approver_position = ""

        if journal.journal_type == "beginning":
            try:
                start_date = self.entity.settings.filter(settings_id="settings_accounting_start").first().settings_value
                start_date = datetime.strptime(start_date,"%Y-%m-%d").date()
            except Exception:
                try:
                    start_date = self.entity.periods[0]["start"]
                except Exception:
                    start_date = None
            return {
                "fund": journal.journal_fund,
                "date": start_date,
                "jev": "Beginning Balance",
                "ref": "",
                "type": journal.journal_type,
                "check": "",
                "obr": "",
                "office": "",
                "name": "",
                "particulars": "Beginning Balance",
                "transaction": "",
                "creator": journal.journal_creator,
                "creator_position": creator_position,
                "created": journal.journal_created,
                "approved": journal.journal_approved_status,
                "approved_date": approved_date,
                "approver": approver,
                "approver_position": approver_position,
            }

        return {
            "fund": journal.journal_fund,
            "date": journal.journal_date,
            "jev": journal.journal_jev,
            "ref": journal.journal_ref,
            "type": journal.journal_type,
            "check": journal.journal_check,
            "obr": journal.journal_obr,
            "office": journal.journal_office,
            "name": journal.journal_name,
            "particulars": journal.journal_particulars,
            "transaction": journal.journal_transaction,
            "creator": journal.journal_creator,
            "creator_position": creator_position,
            "created": journal.journal_created,
            "approved": journal.journal_approved_status,
            "approved_date": approved_date,
            "approver": approver,
            "approver_position": approver_position,
        }
    
class ComputedEntry:
    def __init__(self, entry, account, special=None, control_main=None, control_sub=None, debit=0, credit=0):
        self.entry = entry
        self.account = account
        self.special = special
        self.control_type = self.account.account_type
        self.subsidiary = []
        if control_main:
            self.control_main = control_main
            self.control_main_name = self.control_main.name
            self.control_main_code = self.control_main.code
        else:
            self.control_main = None
            self.control_main_name = None
            self.control_main_code = None

        if control_sub:
            self.control_sub = control_sub
            self.control_sub_name = self.control_sub.name
            self.control_sub_code = self.control_sub.code
        else:
            self.control_sub = None
            self.control_sub_name = None
            self.control_sub_code = None


        self.debit = Decimal(debit or 0)
        self.credit = Decimal(credit or 0)
        
    def normalized(self):
        if self.debit < 0:
            self.credit += abs(self.debit)
            self.debit = Decimal("0.00")

        if self.credit < 0:
            self.debit += abs(self.credit)
            self.credit = Decimal("0.00")

    def add(self, debit=0, credit=0):
        self.debit += Decimal(debit or 0)
        self.credit += Decimal(credit or 0)

    def key(self):
        return (
            self.account.token,
            self.special.token if self.special else None,
            self.control_main,
            self.control_sub,
        )
            
    def as_dict(self):
        return {
            "entry": self.entry,
            "account_token": self.account.token,
            "account_name": self.account.account_name,

            "special_token": self.special.token,
            "special_name": self.special.special_name,

            "debit": float(self.debit),
            "credit": float(self.credit),
        }

class JournalEntry:
    def __init__(self, request, entity):
        self.entity = entity

        self.virtual_cashflows = {
            "non_cashflow": NonCashflowItem(request),
            "internal_cashflow": InternalCashflowItem(request),
            "collection_cashflow": CollectionCashflowItem(request),
        }
        
    def process(self, journal, e=False):
        entries = []

        if e:
            entries = self._process_standard(journal)                
            return self._finalize(entries)
        if journal.journal_type == "collection":
            entries = self._process_collection(journal)
        else:
            entries = self._process_standard(journal)
        return self._finalize(entries)

    def resolve_controls(self, account_type, e):

        def norm(obj, name_field, code_field, code_type, field):
            if not obj:
                return None
            obj.name = getattr(obj, name_field, None)
            obj.code = getattr(obj, code_field, None)
            obj.type = getattr(obj, code_type, None)
            obj.control = getattr(obj,f"{field}|{obj.token}",None)
            return obj
        
        if account_type == "cash":
            control_main = fetchObject(e.entry_cashflow,self.entity.cashflows)
            control_main = norm(control_main, "cashflow_name", "cashflow_code", "cashflow", "cashflows")
            return (control_main, None)
        elif account_type == "bank":
            control_main = fetchObject(e.entry_cashflow,self.entity.cashflows)
            control_main = norm(control_main, "cashflow_name", "cashflow_code", "cashflow", "cashflows")
            control_sub = fetchObject(e.entry_bank,self.entity.banks)
            control_sub = norm(control_sub, "bank_name", "bank_code", "bank", "banks")
            return (control_main, control_sub)
        elif account_type == "tax":
            control_main = fetchObject(e.entry_cashflow,self.entity.cashflows)
            control_main = norm(control_main, "cashflow_name", "cashflow_code", "cashflow", "cashflows")
            control_sub = fetchObject(e.entry_tax,self.entity.taxes)
            control_sub = norm(control_sub, "tax_name", "tax_code", "tax", "taxes")
            return (control_main, control_sub)
        elif account_type == "prior":
            control_main = fetchObject(e.entry_prior,self.entity.accounts)
            control_main = norm(control_main, "account_name", "account_code", "account", "accounts")
            control_sub = fetchObject(e.entry_prior_jev,self.entity.journals)
            control_sub = norm(control_sub, "journal_jev", "journal_fund", "jev", "journals")
            return (control_main, control_sub)
        elif account_type == "policy":
            control_main = fetchObject(e.entry_prior,self.entity.accounts)
            control_main = norm(control_main, "account_name", "account_code", "account", "accounts")
            control_sub = fetchObject(e.entry_prior_jev,self.entity.journals)
            control_sub = norm(control_sub, "journal_jev", "journal_fund", "jev", "journals")
            return (control_main, control_sub)
        else:
            control_main = fetchObject(e.entry_cashflow,self.entity.cashflows)
            control_main = norm(control_main, "cashflow_name", "cashflow_code", "cashflow", "cashflows")
            return (control_main, None)

    def _process_standard(self, journal):
        return [self._from_db_entry(e) for e in journal.entries.all()]

    def _process_collection(self, journal):
        return [self._from_db_entry(e) for e in journal.entries.exclude(entry_remittance_type__in=["col","dep"])]
    
    def _process_collection_entries(self, journal):
        return [self._from_db_entry(e) for e in journal.entries.all()]

    def _from_db_entry(self, e):
        acc_type = e.entry_account.account_type
        control_main, control_sub = self.resolve_controls(acc_type, e)
        return ComputedEntry(
            entry=e,
            account=e.entry_account,
            special=e.entry_special,
        
            control_main=control_main,
            control_sub=control_sub,
            
            debit=e.entry_amount_debit,
            credit=e.entry_amount_credit,
        )

 
    def _finalize(self, entries):
        merged = {}

        for e in entries:
            e.normalized()
            key = e.key()

            if key not in merged:
                merged[key] = e
                merged[key].subsidiary = [e] if e.account.account_type=="subsidiary" else  None
            else:
                merged[key].add(e.debit, e.credit)
                if e.account.account_type=="subsidiary":
                    merged[key].subsidiary.append(e)
        return sorted(
            merged.values(),
            key=lambda x: (
                (x.special.special_code.lower() if x.special and x.special.special_code else ""),
                0 if x.debit > 0 else 1,
                (x.account.account_code.lower() if x.account and x.account.account_code else ""),
            )
        )

class BudgetEntry:
    def __init__(self, request, entity):
        self.entity = entity

    def process(self, journal):
        entries = []

        entries = self._process_standard(journal)

        return self._finalized(entries)

    def process_2(self, journal, budget):
        result = journal.budget_entries.filter(
                entry_budget__in=budget
            ).aggregate(
                amount=Sum('entry_amount'),
                count=Count('pk')
            )

        return result['amount'] or 0, result['count'] > 0
    
    def _process_standard(self,journal):
        return [self._from_db_entry(e) for e in journal.budget_entries.all()]
    
    def _from_db_entry(self, e):   
        return ComputedEntry(
            budget = e.entry_budget,
            amount = e.entry_amount
        )
    
    def _finalize(self, entries):
        merged = {}

        for e in entries:
            e.normalized()
            key = e.key()

            if key not in merged:
                merged[key] = e
            else:
                merged[key].add(e.amount)

        return sorted(
            merged.values()
        )
    
class ComputedCashflow:
    def __init__(self, cashflow, amount,debit,credit):
        self.cashflow = cashflow
        self.amount = amount
        self.debit = debit
        self.credit = credit

    def normalized(self):
        return self

    def key(self):
        return self.cashflow.token

    def add(self, amount):
        self.amount += amount

class CashflowEntry:
    def __init__(self, request, entity):
        self.entity = entity
        self.request = request

    def process(self, journal):
        entries = journal.entries.all()
        
        cashflows = {}
        if not entries.filter(entry_account__account_type__in=["cash", "bank", "petty"]).exists():
            return []
        
        if not entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"]).exists():
            return []

        if not journal.journal_cashflow in ["true",True]:
            entries = entries.filter(entry_account__account_type__in=["cash", "bank", "petty"])
            for e in entries:
  
                debit = e.entry_amount_debit
                credit = e.entry_amount_credit
                amount = debit - credit

                key = "noncashflow"
                if key not in cashflows:
                    cashflows[key] = {"cashflow": "noncashflow","amount": amount, "debit": debit, "credit": credit}
                else:
                    cashflows[key]["amount"] += amount

            return [
                ComputedCashflow(cashflow=x["cashflow"],amount=x["amount"],debit=x["debit"],credit=x["credit"])
                for x in cashflows.values()
            ]
        
        has_cashflow = journal.entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"]).filter(Q(entry_cashflow__isnull=False) | Q(entry_account__account_cashflow__isnull=False)).exists()
        if not has_cashflow:
            entries = entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"])
            for e in entries:

                credit = e.entry_amount_credit
                if not credit == 0:
                    key = "undetermined_inflow"
                    if key not in cashflows:
                        cashflows[key] = {"cashflow": "undetermined_inflow","amount": 0, "debit": 0, "credit": credit}
                    else:
                        cashflows[key]["credit"] += credit

                debit = e.entry_amount_debit
                if not debit == 0:
                    key = "undetermined_outflow"
                    if key not in cashflows:
                        cashflows[key] = {"cashflow": "undetermined_outflow","amount": 0, "debit": debit, "credit": 0}
                    else:
                        cashflows[key]["debit"] += debit

            return [
                ComputedCashflow(cashflow=x["cashflow"],amount=x["amount"],debit=x["debit"],credit=x["credit"])
                for x in cashflows.values()
            ]
            
        entries = entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"])
        for e in entries:
            
            debit = e.entry_amount_debit
            credit = e.entry_amount_credit
            amount = credit - debit
            cashflow = e.entry_cashflow
            if not cashflow:
                cashflow = e.entry_account.account_cashflow

            if not cashflow:
                continue
                
            key = cashflow.token
            if key not in cashflows:
                cashflows[key] = {"cashflow": e.entry_cashflow,"amount": amount, "debit": debit, "credit": credit}
            else:
                cashflows[key]["amount"] += amount

        return [
                ComputedCashflow(cashflow=x["cashflow"],amount=x["amount"],debit=x["debit"],credit=x["credit"])
            for x in cashflows.values()
        ]

    def process_2(self,journal,token):
        entries = journal.entries.all()

        amount = 0
        c = False
        if not entries.filter(entry_account__account_type__in=["cash", "bank", "petty"]).exists():
            return amount, c

        if not entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"]).exists():
            return amount, c
        
        if token == "noncashflow":
            if journal.journal_cashflow in ["true",True]:
                return amount, c

            for e in entries:
                if not e.entry_account.account_type in ["cash", "bank", "petty"]:
                    continue
                
                amount += e.entry_amount_debit - e.entry_amount_credit
                c = True

            return amount, c
        
        if token == "undetermined_inflow":
            if not journal.journal_cashflow in ["true",True]:
                return amount, c
            
            has_cashflow = journal.entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"]).filter(Q(entry_cashflow__isnull=False) | Q(entry_account__account_cashflow__isnull=False)).exists()
            if has_cashflow:
                return amount, c
            
            entries = entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"])
            for e in entries:
                if e.entry_account.account_type in ["cash", "bank", "petty"]:
                    continue

                if e.entry_amount_credit == 0:
                    continue

                amount += e.entry_amount_credit
                c = True

            return amount, c
        
        if token == "undetermined_outflow":
            if not journal.journal_cashflow in ["true",True]:
                return amount, c
            
            has_cashflow = journal.entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"]).filter(Q(entry_cashflow__isnull=False) | Q(entry_account__account_cashflow__isnull=False)).exists()
            if has_cashflow:
                return amount, c
            
            entries = entries.exclude(entry_account__account_type__in=["cash", "bank", "petty"])
            for e in entries:
                if e.entry_amount_debit == 0:
                    continue

                amount += e.entry_amount_debit
                c = True

            return amount, c
        
        if not journal.journal_cashflow in ["true",True]:
            return amount, c

        for e in entries:
            if e.entry_account.account_type in ["cash", "bank", "petty"]:
                continue

            x = e.entry_amount_credit -  e.entry_amount_debit
            cashflow = e.entry_cashflow
            if not cashflow:
                cashflow = e.entry_account.account_cashflow

            if not cashflow:
                continue

            if cashflow.token == token.token:
                amount += x
                c = True

        return amount, c

class UnapprovedEntry:
    def __init__(self, request, entity):
        self.entity = entity

    def process(self, journal):
        entries = journal.entries
        c = True if entries.count() > 0 else False
        return  c
    
class AccountEntry:
    def __init__(self, request, entity):
        self.entity = entity

    def process(self, journal, account):
        entries = journal.entries.filter(entry_account=account)

        debit = 0
        credit = 0
        c = False
        for e in entries:
            debit += e.entry_amount_debit or 0
            credit += e.entry_amount_credit or 0
            c = True

        return debit, credit, c
    
class PerformanceEntry:
    def __init__(self, request, entity):
        self.entity = entity

    def process(self, journal):
        entries = journal.entries.filter(entry_account__account_class__in=["pl", "oci"])
        
        accounts = {}
            
        for e in entries:
            if e.entry_account.account_balance == "debit":
                amount = e.entry_amount_debit - e.entry_amount_credit
            else:
                amount = e.entry_amount_credit - e.entry_amount_debit

            key = e.entry_account.token
            if key not in accounts:
                accounts[key] = {"account": e.entry_account,"amount": amount}
            else:
                accounts[key]["amount"] += amount

        return [
            ComputedCashflow(account=x["account"],amount=x["amount"])
            for x in accounts.values()
        ]
    
class DeleteEntry:
    def __init__(self, request, entity):
        self.entity = entity

    def process(self, journal):
        if not journal:
            return False
        if journal.journal_approved_status in ["approved", "modify"]:
            return True
        if journal.receipts.exists():
            return True
        if journal.budget_entries.exists():
            return True
        if journal.attachment_entries.exists():
            return True
        if journal.entries_jev.exists():
            return True
        return False

    def process_bulk(self, journals):
        ids = [j.token for j in journals]

        approved = set(self.entity.journals.filter(token__in=ids,journal_approved_status__in=["approved", "modify"]).values_list("token", flat=True))
        receipts = set(self.entity.receipts.filter(receipts_journal_id__in=ids).values_list("receipts_journal_id", flat=True))
        budgets = set(self.entity.budget_entries.filter(entry_journal_id__in=ids).values_list("entry_journal_id", flat=True))
        attachments = set(self.entity.attachment_entries.filter(entry_journal_id__in=ids).values_list("entry_journal_id", flat=True))
        entries = set(self.entity.entries.filter(entry_prior_jev_id__in=ids).values_list("entry_prior_jev_id", flat=True))

        return {
            j.token: (
                j.token in approved
                or j.token in receipts
                or j.token in budgets
                or j.token in attachments
                or j.token in entries
            )
            for j in journals
        }
        
def report_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    journals = entity.journals.all().order_by(
        "journal_fund", "journal_date", "journal_jev"
    )

    html = """
    <html>
    <head>
        <title>Journal Report</title>
        <style>
            body { font-family: monospace; padding: 20px; }
            table { border-collapse: collapse; margin-bottom: 40px; width: 100%; }
            th, td { border: 1px solid #ccc; padding: 6px 10px; text-align: right; }
            th { background: #f5f5f5; }
            th.left, td.left { text-align: left; }
            h3 { margin-top: 40px; }
        </style>
    </head>
    <body>
        <h1>Journal Report</h1>
    """
    presenter = JournalInfo(entity)
    entry = JournalEntry(request,entity)

    for j in journals:
        info = presenter.get_info(j)
        rows = entry.process(j)

        total_debit = sum(e.debit for e in rows)
        total_credit = sum(e.credit for e in rows)

        html += f"""
        <h3>
            {info['type']} |
            {info['date']} |
            {info['jev']} |
            {info['particulars']} |
            Fund: {info['fund']}
        </h3>
        """

        html += """
        <table>
            <thead>
                <tr>
                    <th class="left">Account</th>
                    <th class="left">Special</th>
                    <th>Debit</th>
                    <th>Credit</th>
                </tr>
            </thead>
            <tbody>
        """
        for r in rows:
            html += f"""
            <tr>
                <td class="left">{getattr(r.special, "special_code", "")} - {getattr(r.special, "special_name", "")}</td>
                <td class="left">{getattr(r.account, "account_code", "")} - {getattr(r.account, "account_name", "")} {f"({getattr(r.control_sub, 'code', '')} {getattr(r.control_sub, 'name', '')})" if r.control_sub else ""}</td>
                <td>{"-" if r.debit == 0 else f"{r.debit:,.2f}"}</td>
                <td>{"-" if r.credit == 0 else f"{r.credit:,.2f}"}</td>
            </tr>
            """

        html += f"""
            <tr>
                <td colspan="2"><strong>TOTAL</strong></td>
                <td><strong>{total_debit:,.2f}</strong></td>
                <td><strong>{total_credit:,.2f}</strong></td>
            </tr>
        """

        html += "</tbody></table>"

    html += "</body></html>"

    return HttpResponse(html)