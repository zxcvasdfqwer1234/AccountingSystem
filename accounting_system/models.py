from django.contrib.auth.models import User
from django.db import models
from django.db.models import F, Case, When, Value, IntegerField
from django.db.models.signals import post_save
from django.utils import timezone
from django.dispatch import receiver
from datetime import datetime,date,timedelta
from pathlib import Path
import threading
import uuid

STATUS_CHOICES = (
    ("active", "Active"),
    ("inactive", "Inactive"),
)
    
class WhitelistedIP(models.Model):
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    ip_address = models.GenericIPAddressField(unique=True)
    status = models.CharField(max_length=8, choices=STATUS_CHOICES, default="inactive")
    allowed_until = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def check_expiry(self):
        if self.allowed_until and timezone.now() > self.allowed_until:
            if self.status != "inactive":
                self.status = "inactive"
                self.save(update_fields=["status"])
        return self.status
    
    def __str__(self):
        return self.ip_address

_user = threading.local()
def set_current_user(user):
    _user.value = user

def get_current_user():
    return getattr(_user, "value", None)
    
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    token = models.UUIDField(primary_key=False,default=uuid.uuid4,editable=False)
    fullname = models.TextField(default="Unknown")
    position = models.TextField(default="Unknown")
    office = models.TextField(default="Unknown")
    version = models.TextField(default="v10000")
    verse = models.TextField(blank=True,null=True)
    theme = models.TextField(blank=True,null=True)
    created_by = models.ForeignKey('self',blank=True,null=True, on_delete=models.SET_NULL)
    password_changed = models.CharField(max_length=8, default=False)
    locked = models.DateTimeField(blank=True,null=True)
        
    def is_locked_out(self): 
        return self.locked and timezone.now() < self.locked
    
    def remaining_minutes(self):
        if not self.locked:
            return 0
        remaining_seconds = (self.locked - timezone.now()).total_seconds()
        return max(0, int(remaining_seconds // 60))

    def save(self, *args, **kwargs):
        self._actor = get_current_user()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.user.username

class File_storage(models.Model):
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    address = models.TextField()

    def __str__(self):
        return self.address
    
    @property
    def path(self):
        return Path(self.address)
    
    @property
    def files(self):
        if not self.path.is_dir():
            return []

        return [
            item
            for item in self.path.iterdir()
            if item.is_file()
        ]
    
    @property
    def filenames(self):
        return [
            file.name
            for file in self.files
        ]
    
    def file(self, filename):
        if not filename:
            return None

        for file in self.files:
            if file.stem == filename:
                return file

        return None
    
    @classmethod
    def find_file(cls, filename):
        if not filename:
            return None

        filename = Path(filename).stem

        for storage in cls.objects.all():
            file = storage.file(filename)

            if file:
                return file

        return None

class Entity(models.Model):
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    name = models.CharField(max_length=255)
    status = models.CharField(max_length=10,blank=True,null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def periods(self):
        def get_setting(settings_id):
            try:
                return self.settings.get(settings_id=settings_id).settings_value
            except Settings.DoesNotExist:
                return None
            
        current_year = datetime.today().year
        start_val = get_setting("settings_accounting_start") or f"{current_year}-01-01"
        end_val   = get_setting("settings_accounting_end") or "12-31"

        if not (start_val and end_val):
            return []
        try:
            start_date = datetime.strptime(start_val, "%Y-%m-%d").date()
        except ValueError:
            return []
        
        journal_last = self.journals.exclude(journal_type="beginning").order_by("-journal_date").first()
        year_end = journal_last.journal_date.year if journal_last else start_date.year
        year_start = start_date.year

        try:
            end_month, end_day = map(int, end_val.split("-"))
        except Exception:
            return []
        
        periods = []
        for year in range(year_start, year_end + 1):
            key = f"{year}"
            end_dt = date(year, end_month, end_day)

            if end_dt <= start_date:
                start_dt = start_date
            else:
                prev_end = date(year - 1, end_month, end_day)
                start_dt = prev_end + timedelta(days=1)

            periods.append({
                "year": year,
                "start": start_dt,
                "end": end_dt,
            })

        return periods
        
    @property
    def cutoffs_all(self):
        cutoffs = []
        ledger_cutoff = set()

        journal_last = self.journals.order_by("-journal_date").first()
        last_date = journal_last.journal_date if journal_last else None


        for c in self.cutoffs.all():
            cutoffs.append({
                "date": c.cutoff_date,
                "date_display": c.cutoff_date.strftime("%B %d, %Y"), 
                "description": c.cutoff_description,
            })
            ledger_cutoff.add(c.cutoff_date)

        periods = self.periods
        if periods:
            first_start = periods[0]["start"]
            last_end = periods[-1]["end"]

            d = date(first_start.year, first_start.month, 1)
            while d <= last_end:
                next_month = d.replace(day=28) + timedelta(days=4)
                month_end = next_month - timedelta(days=next_month.day)
                if month_end not in ledger_cutoff:
                    cutoffs.append({
                        "date": month_end,
                        "date_display": month_end.strftime("%B %d, %Y"), 
                        "description": f"Month-end cutoff {month_end.strftime('%B %Y')}",
                    })
                    ledger_cutoff.add(month_end)
                if d.month == 12:
                    d = date(d.year + 1, 1, 1)
                else:
                    d = date(d.year, d.month + 1, 1)

        cutoffs.sort(key=lambda x: x["date"])

        for i, c in enumerate(cutoffs):
            c["last"] = False
            if last_date and c["date"] >= last_date:
                c["last"] = True
                break

        return cutoffs
    
    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self._actor = get_current_user()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class Entity_permission(models.Model):
    related = "permission"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related,blank=True,null=True)

    profile = models.ForeignKey(Profile,on_delete=models.CASCADE,related_name=related)
    code = models.CharField(max_length=50)

    def __str__(self):
        return self.code

class Settings(models.Model):
    related = "settings"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    settings_id = models.CharField(max_length=255)
    settings_name = models.CharField(max_length=255)
    settings_value = models.TextField(blank=True,null=True)
    settings_type = models.CharField(max_length=50)
    settings_selection = models.TextField(blank=True,null=True)
    settings_explanation = models.TextField(blank=True,null=True)

    class Meta:
        unique_together = ("entity", "settings_id")

    def save(self, *args, **kwargs):
        self._actor = get_current_user()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.settings_name

class Charts_cashflows(models.Model):
    related = "cashflows"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    cashflow_code = models.CharField(max_length=255)
    cashflow_name =  models.CharField(max_length=255)
    cashflow_class = models.CharField(max_length=255)
    cashflow_class_sub = models.CharField(max_length=255)
    cashflow_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["cashflow_code","cashflow_name"]

    def __str__(self):
        return f"{self.cashflow_code} {self.cashflow_name}"  

class Charts_groups(models.Model):
    related = "groups"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    group_code = models.CharField(max_length=255)
    group_name =  models.CharField(max_length=255)
    group_class = models.CharField(max_length=255)
    group_class_sub = models.CharField(max_length=255,blank=True,null=True)
    group_balance = models.CharField(max_length=255)
    group_nominal = models.CharField(max_length=255)
    group_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["group_code","group_name"]

    def __str__(self):
        return f"{self.group_code} {self.group_name}"  

class Charts_accounts(models.Model):
    related = "accounts"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    account_group = models.ForeignKey(Charts_groups,on_delete=models.CASCADE,related_name=related)
    account_code = models.CharField(max_length=255)
    account_code_alt =models.CharField(max_length=255)
    account_name = models.CharField(max_length=255)
    account_class = models.CharField(max_length=255)
    account_class_sub = models.CharField(max_length=255,blank=True,null=True)
    account_type = models.CharField(max_length=255,blank=True,null=True)
    account_parent = models.ForeignKey("self",on_delete=models.CASCADE,related_name=f"{related}_parent",blank=True,null=True)
    account_description = models.TextField(blank=True,null=True)
    account_balance = models.CharField(max_length=255)
    account_nominal = models.CharField(max_length=255)
    account_cashflow = models.ForeignKey(Charts_cashflows,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    account_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["account_code","account_name"]

    def __str__(self):
        return f"{self.account_code} {self.account_name}"

class Charts_subs(models.Model):
    related = "sub_accounts"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    sub_code = models.CharField(max_length=255)
    sub_name = models.CharField(max_length=255,blank=True,null=True)
    sub_account = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=related)
    sub_description = models.TextField(blank=True,null=True)
    sub_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["sub_code","sub_name"]

    def __str__(self):
        return f"{self.sub_code} {self.sub_name}"

class Setup_banks(models.Model):
    related = "banks"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    bank_code = models.CharField(max_length=255)
    bank_name = models.CharField(max_length=255)
    bank_account_number = models.CharField(max_length=255)
    bank_branch = models.CharField(max_length=255)
    bank_abbrv = models.CharField(max_length=255)
    bank_description = models.TextField(blank=True,null=True)
    bank_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["bank_code","bank_name"]

    def __str__(self):
        return f"{self.bank_code} {self.bank_name}"

class Setup_funds(models.Model):
    related = "funds"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    fund_code = models.CharField(max_length=255)
    fund_name = models.CharField(max_length=255)
    fund_description = models.TextField(blank=True,null=True)
    fund_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["fund_code","fund_name"]

    def __str__(self):
        return f"{self.fund_code} {self.fund_name}"
    
class Setup_specials(models.Model):
    related = "specials"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    special_code = models.CharField(max_length=255)
    special_name = models.CharField(max_length=255)
    special_description = models.TextField(blank=True,null=True)
    special_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["special_code","special_name"]

    def __str__(self):
        return f"{self.special_code} {self.special_name}"
     
class Setup_cutoffs(models.Model):
    related = "cutoffs"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    cutoff_date = models.DateField()
    cutoff_description = models.TextField()

    class Meta:
        ordering = ["cutoff_date","cutoff_description"]

    def __str__(self):
        return f"{self.cutoff_date} {self.cutoff_description}"
    
class Setup_offices(models.Model):
    related = "offices"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    office_code = models.CharField(max_length=255)
    office_name = models.CharField(max_length=255)
    office_description = models.TextField(blank=True,null=True)
    office_incharge= models.CharField(max_length=255)
    office_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["office_code","office_name"]

    def __str__(self):
        return f"{self.office_code} {self.office_name}"
    
class Setup_taxes(models.Model):
    related = "taxes"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    tax_code = models.CharField(max_length=255)
    tax_rate = models.TextField(max_length=100)
    tax_name = models.TextField(max_length=100)
    tax_description = models.TextField(blank=True,null=True)
    tax_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["tax_code","tax_name"]

    def __str__(self):
        return f"{self.tax_code} {self.tax_rate}"
    
class Setup_transactions(models.Model):
    related = "transactions"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    transaction_code = models.CharField(max_length=255)
    transaction_name = models.CharField(max_length=255)
    transaction_description = models.TextField(blank=True,null=True)
    transaction_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["transaction_code","transaction_name"]

    def __str__(self):
        return f"{self.transaction_code} {self.transaction_name}"
    
class Setup_documents(models.Model):
    related = "documents"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    document_code = models.CharField(max_length=255)
    document_name = models.TextField(max_length=100)
    document_description = models.TextField(blank=True,null=True)
    document_status = models.CharField(max_length=10,blank=True,null=True)

    class Meta:
        ordering = ["document_code","document_name"]

    def __str__(self):
        return f"{self.document_code} {self.document_name}"

class Budget_accounts(models.Model):
    related = "budgets"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    budget_type = models.CharField(max_length=255)
    budget_period = models.CharField(max_length=255)
    budget_parent = models.ForeignKey("self",on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    budget_office = models.ForeignKey(Setup_offices,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    budget_category = models.CharField(max_length=255,blank=True,null=True)
    budget_account = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    budget_date = models.DateField(blank=True,null=True)
    budget_code = models.CharField(max_length=255,blank=True,null=True)
    budget_name = models.CharField(max_length=255,blank=True,null=True)
    budget_reference = models.CharField(max_length=255,blank=True,null=True)
    budget_amount =  models.DecimalField(max_digits=20, decimal_places=2,blank=True,null=True)
    budget_status = models.CharField(max_length=255,blank=True,null=True)

    class Meta:
        ordering = ["-budget_period","budget_account","budget_code","budget_name"]

    def __str__(self):
        return f"{self.budget_code} {self.budget_name}"
    
class Others_fields(models.Model):
    related = "fields"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    
    created = models.DateTimeField(auto_now_add=True)
    creator = models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=related)
    imported = models.CharField(max_length=255,blank=True,null=True)
    status = models.CharField(max_length=10,blank=True,null=True)

    account = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=related)
    sub_account = models.ForeignKey(Charts_subs,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    office = models.ForeignKey(Setup_offices,on_delete=models.PROTECT,related_name=related,blank=True,null=True)

    code = models.CharField(max_length=255)
    name = models.CharField(max_length=255,blank=True,null=True)
    number = models.CharField(max_length=255,blank=True,null=True)
    accountable = models.CharField(max_length=255,blank=True,null=True)
    description = models.TextField(blank=True,null=True)
    date = models.DateField(blank=True,null=True)
    remarks = models.TextField(blank=True,null=True)
    counts = models.CharField(max_length=10,blank=True,null=True)
    
    method = models.CharField(max_length=20)
    date_started = models.DateField(blank=True,null=True)
    date_ended = models.DateField(blank=True,null=True)
    frequency = models.CharField(max_length=20,blank=True,null=True)
    life = models.CharField(max_length=10,blank=True,null=True)
    salvage = models.DecimalField(max_digits=20, decimal_places=2,blank=True,null=True)
    location = models.CharField(max_length=255,blank=True,null=True)

    rate =  models.DecimalField(max_digits=20, decimal_places=2,blank=True,null=True)
    monthly =  models.DecimalField(max_digits=20, decimal_places=2,blank=True,null=True)

    info_address = models.CharField(max_length=255,blank=True,null=True)
    info_contact = models.CharField(max_length=255,blank=True,null=True)
    info_office = models.CharField(max_length=255,blank=True,null=True)
    info_business = models.CharField(max_length=255,blank=True,null=True)
    info_tin = models.CharField(max_length=255,blank=True,null=True)

    property_land_lot = models.CharField(max_length=255,blank=True,null=True)
    property_land_title = models.CharField(max_length=255,blank=True,null=True)
    property_land_area = models.CharField(max_length=255,blank=True,null=True)
    property_land_classification = models.CharField(max_length=255,blank=True,null=True)
    property_land_td = models.TextField(blank=True,null=True)

    property_bldg_made = models.CharField(max_length=255,blank=True,null=True)
    property_bldg_floor = models.CharField(max_length=255,blank=True,null=True)
    property_bldg_area = models.CharField(max_length=255,blank=True,null=True)

    property_road_made = models.CharField(max_length=255,blank=True,null=True)
    property_road_length = models.CharField(max_length=255,blank=True,null=True)
    property_road_width = models.CharField(max_length=255,blank=True,null=True)
    property_road_thickness = models.CharField(max_length=255,blank=True,null=True)

    class Meta:
        ordering = ["code","name"]

    def __str__(self):
        return f"{self.code}"
    
class Transactions_journal(models.Model):
    related = "journals"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    journal_fund = models.ForeignKey(Setup_funds,on_delete=models.PROTECT,related_name=related)
    journal_date = models.DateField(blank=True,null=True)
    journal_jev = models.CharField(max_length=255,blank=True,null=True)
    journal_ref = models.CharField(max_length=255,blank=True,null=True)
    journal_type = models.CharField(max_length=255)
    journal_bank = models.ForeignKey(Setup_banks,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    journal_cashflow = models.CharField(max_length=255,blank=True,null=True)
    journal_check = models.CharField(max_length=255,blank=True,null=True)
    journal_obr = models.CharField(max_length=255,blank=True,null=True)
    journal_office = models.ForeignKey(Setup_offices,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    journal_name = models.TextField(blank=True,null=True)
    journal_particulars = models.TextField(blank=True,null=True)
    journal_transaction = models.ForeignKey(Setup_transactions,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    journal_creator = models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=related)
    journal_creator_budget = models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=f"{related}_budget",blank=True,null=True)
    journal_creator_attachment = models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=f"{related}_attachment",blank=True,null=True)
    journal_approved_status = models.CharField(max_length=255,blank=True,null=True)
    journal_approved_date = models.DateField(blank=True,null=True)
    journal_approver =  models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=f"{related}_approver",blank=True,null=True)
    journal_created = models.DateTimeField(auto_now_add=True)
    journal_import = models.CharField(max_length=255,blank=True,null=True)

    class Meta:
        ordering = ["journal_date","journal_fund","journal_jev"]
        
    def __str__(self):
        return self.journal_jev if self.journal_jev else self.journal_fund.fund_code

class Transactions_entry(models.Model):
    related = "entries"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    
    entry_journal = models.ForeignKey(Transactions_journal,on_delete=models.CASCADE,related_name=related)
    entry_special = models.ForeignKey(Setup_specials,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    entry_account = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=related)
    entry_cashflow = models.ForeignKey(Charts_cashflows,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    entry_bank = models.ForeignKey(Setup_banks,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    entry_tax = models.ForeignKey(Setup_taxes,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    entry_prior = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=f"{related}_prior",blank=True,null=True)
    entry_prior_jev = models.ForeignKey(Transactions_journal,on_delete=models.PROTECT,related_name=f"{related}_jev",blank=True,null=True)
    entry_prior_particulars = models.TextField(blank=True,null=True)
    entry_amount_debit = models.DecimalField(max_digits=20,decimal_places=2,blank=True,null=True)
    entry_amount_credit = models.DecimalField(max_digits=20,decimal_places=2,blank=True,null=True)
    entry_amount_debit_formula = models.TextField(blank=True,null=True)
    entry_amount_credit_formula = models.TextField(blank=True,null=True)

    entry_remittance = models.ForeignKey("self",on_delete=models.CASCADE,related_name=related,blank=True,null=True)
    entry_remittance_type = models.CharField(max_length=255,blank=True,null=True)
    entry_remittance_number = models.CharField(max_length=255,blank=True,null=True)
    entry_remittance_name = models.CharField(max_length=255,blank=True,null=True)
    
    entry_control = models.ForeignKey(Others_fields,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    entry_control_type = models.CharField(max_length=255,blank=True,null=True)
    entry_control_particulars = models.TextField(blank=True,null=True)
    entry_control_quantity = models.CharField(max_length=255,blank=True,null=True)
    entry_control_life = models.CharField(max_length=10,blank=True,null=True)

    entry_tax_name = models.CharField(max_length=255,blank=True,null=True)

    def __str__(self):
        return self.entry_journal.journal_jev if self.entry_journal.journal_jev else self.entry_journal.journal_fund.fund_code
    
    class Meta:
        ordering = [
            F("entry_journal__journal_date").asc(nulls_first=True),
            "entry_journal__journal_fund",
            "entry_journal__journal_jev",
            Case(
                When(entry_account__account_balance="debit", entry_amount_debit__gt=0, then=Value(0)),
                default=Value(1),
                output_field=IntegerField()
            ),
            Case(
                When(entry_account__account_balance="credit", entry_amount_credit__gt=0, then=Value(0)),
                default=Value(1),
                output_field=IntegerField()
            ),
            "entry_account",
        ]
        # ordering = [F("entry_journal__journal_date").asc(nulls_first=True),"entry_journal__journal_fund","entry_journal__journal_jev",]
        
class Transactions_receipts(models.Model):
    related = "receipts"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)

    receipts_journal = models.ForeignKey(Transactions_journal,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    receipts_remittance = models.ForeignKey(Transactions_entry,on_delete=models.PROTECT,related_name=related,blank=True,null=True)

    receipts_label_rcd = models.CharField(max_length=255,blank=True,null=True)
    receipts_label_rem = models.CharField(max_length=255,blank=True,null=True)

    receipts_or_form = models.CharField(max_length=255,blank=True,null=True)
    receipts_or_number = models.CharField(max_length=255,blank=True,null=True)
    receipts_or_date = models.DateField(blank=True,null=True)
    receipts_or_name = models.CharField(max_length=255,blank=True,null=True)
    receipts_or_particulars = models.TextField(blank=True,null=True)
    receipts_or_amount = models.DecimalField(max_digits=20,decimal_places=2,blank=True,null=True)
    receipts_income_account = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=related)
    receipts_income_cashflow = models.ForeignKey(Charts_cashflows,on_delete=models.PROTECT,related_name=related,blank=True,null=True)

    receipts_control = models.ForeignKey(Others_fields,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    receipts_control_type = models.CharField(max_length=255,blank=True,null=True)
    receipts_control_particulars = models.TextField(blank=True,null=True)
    receipts_control_quantity = models.CharField(max_length=255,blank=True,null=True)

    receipts_bank = models.ForeignKey(Setup_banks,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    receipts_tax = models.ForeignKey(Setup_taxes,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    receipts_tax_name = models.CharField(max_length=255,blank=True,null=True)
    receipts_prior = models.ForeignKey(Charts_accounts,on_delete=models.PROTECT,related_name=f"{related}_prior",blank=True,null=True)
    receipts_prior_jev = models.ForeignKey(Transactions_journal,on_delete=models.PROTECT,related_name=f"{related}_jev",blank=True,null=True)
    receipts_prior_particulars = models.TextField(blank=True,null=True)

    def __str__(self):
        return f"{self.receipts_or_form} {self.receipts_or_number}"
    
class Transactions_budget(models.Model):
    related = "budget_entries"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    entry_journal = models.ForeignKey(Transactions_journal,on_delete=models.PROTECT,related_name=related)
    entry_budget = models.ForeignKey(Budget_accounts,on_delete=models.PROTECT,related_name=related)
    entry_amount = models.DecimalField(max_digits=20,decimal_places=2,blank=True,null=True)
    entry_amount_formula = models.TextField(blank=True,null=True)

    def __str__(self):
        return f"{self.entry_budget.budget_code} {self.entry_budget.budget_name}"

class Transactions_attachment(models.Model):
    related = "attachment_entries"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    entry_journal = models.ForeignKey(Transactions_journal,on_delete=models.PROTECT,related_name=related)
    entry_attachment = models.ForeignKey(Setup_documents,on_delete=models.PROTECT,related_name=related)
    entry_reference = models.CharField(max_length=255,blank=True,null=True)
    entry_filename = models.CharField(max_length=255,blank=True,null=True)

    def __str__(self):
        return f"{self.entry_attachment.document_code} {self.entry_attachment.document_name}"

class Transactions_recon(models.Model):
    related = "recon_entries"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.PROTECT,related_name=related)
    recon_bank = models.ForeignKey(Setup_banks,on_delete=models.PROTECT,related_name=related)
    recon_journal = models.ForeignKey(Transactions_journal,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    recon_journal_entry = models.ForeignKey(Transactions_entry,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    recon_entry = models.ForeignKey("self",on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    recon_type = models.CharField(max_length=255,blank=True,null=True)
    recon_date = models.DateField(blank=True,null=True)
    recon_name = models.CharField(max_length=255,blank=True,null=True)
    recon_check = models.CharField(max_length=255,blank=True,null=True)
    recon_reference = models.CharField(max_length=255,blank=True,null=True)
    recon_particulars = models.TextField(blank=True,null=True)
    recon_others = models.TextField(blank=True,null=True)
    recon_date_cleared = models.DateField(blank=True,null=True)
    recon_creator = models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=related,blank=True,null=True)
    recon_debit = models.DecimalField(max_digits=20,decimal_places=2,blank=True,null=True)
    recon_credit = models.DecimalField(max_digits=20,decimal_places=2,blank=True,null=True)

    def __str__(self):
        return f"{self.recon_bank.bank_code} {self.recon_type}"
    
class Form_reports(models.Model):
    related = "reports"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related)
    form_type = models.CharField(max_length=255,blank=True,null=True)
    form_parent = models.ForeignKey("self",on_delete=models.CASCADE,related_name=related,blank=True,null=True)
    form_order = models.CharField(max_length=255,blank=True,null=True)
    form_name = models.CharField(max_length=255,blank=True,null=True)
    form_category = models.CharField(max_length=255,blank=True,null=True)
    form_group = models.ForeignKey(Charts_groups,on_delete=models.CASCADE,related_name=related,blank=True,null=True)
    form_expand = models.CharField(max_length=255,blank=True,null=True)
    form_note = models.CharField(max_length=255,blank=True,null=True)
    
    class Meta:
        ordering = ["form_order"]

    def __str__(self):
        return f"{self.form_type}"

class printedForm(models.Model):
    related = "printed"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    entity = models.ForeignKey(Entity,on_delete=models.PROTECT,related_name=related)
    report_html = models.BinaryField(blank=True,null=True)
    report_type = models.CharField(max_length=255)
    report_description = models.TextField(blank=True,null=True)
    report_creator = models.ForeignKey(Profile,on_delete=models.PROTECT,related_name=related)
    report_created = models.DateTimeField(auto_now_add=True)
    report_status = models.CharField(max_length=8, blank=True,null=True)
    
    class Meta:
        ordering = ["-report_created"]

    def __str__(self):
        return self.token

class Logs(models.Model):
    related = "logs"
    token = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)

    log_model = models.CharField(max_length=255,blank=True,null=True)
    log_model_django = models.CharField(max_length=255,blank=True,null=True)
    log_label = models.CharField(max_length=255,blank=True,null=True)
    log_type = models.CharField(max_length=10,blank=True,null=True)
    log_entity = models.ForeignKey(Entity,on_delete=models.CASCADE,related_name=related,blank=True,null=True)
    log_old_form = models.BinaryField(blank=True,null=True)
    log_new_form = models.BinaryField(blank=True,null=True)
    log_old_field = models.TextField(blank=True,null=True)
    log_new_field = models.TextField(blank=True,null=True)
    log_description = models.TextField(blank=True,null=True)
    log_user = models.ForeignKey(Profile,on_delete=models.CASCADE,related_name=related)
    log_name = models.CharField(max_length=255,blank=True,null=True)
    log_date = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ["-log_date"]
        
DEFAULT_ENTITY_SETTINGS = [
    dict(zip(
        ("settings_id",
         "settings_name",
         "settings_value",
         "settings_selection",
         "settings_type",
         "settings_explanation"),
        row
    ))
    for row in [
        # [settings_id,                          settings_name,                                  settings_value,                         settings_selection, settings_type, settings_explanation]
        ["settings_name",                       "Business Name",                                                     "",                                          "text",          "info",       "Set entity name"],
        ["settings_address_1",                  "Header Line 1",                                                     "",                                          "text",          "info",       "Set header line 1"],
        ["settings_address_2",                  "Header Line 2",                                                     "",                                          "text",          "info",       "Set header line 2"],
        ["settings_address_3",                  "Header Line 3",                                                     "",                                          "text",          "info",       "Set header line 3"],
        ["settings_address_4",                  "Header Line 4",                                                     "",                                          "text",          "info",       "Set header line 4"],
        ["settings_signatory",                  "Signatory Name",                                                    "",                                          "text",          "info",       "Set signatory name"],
        ["settings_signatory_position",         "Signatory Position",                                                "",                                          "text",          "info",       "Set signatory position"],
        ["settings_logo_1",                     "Left Header Logo",                                                  "",                                          "photo",         "info",       "Set left side header logo"],
        ["settings_logo_2",                     "Right Header Logo",                                                 "",                                          "photo",         "info",       "Set right side header logo"],
        ["journal_columnDebit_CRJ_col",         "Cash Receipts - Collection Debit Column",                           "",                                          "text",          "journal",    ""],
        ["journal_columnDebit_CRJ_col_s",       "Cash Receipts - Collection Debit Column Special Account",           "",                                          "text",          "special",    ""],
        ["journal_columnDebit_CRJ_col_c",       "Cash Receipts - Collection Debit Column Control Account",           "",                                          "text",          "control",    ""],
        ["journal_columnCredit1_CRJ_col",       "Cash Receipts - Collection Credit Column 1",                        "",                                          "text",          "journal",    ""],
        ["journal_columnCredit1_CRJ_col_s",     "Cash Receipts - Collection Credit Column 1 Special Account",        "",                                          "text",          "special",    ""],
        ["journal_columnCredit1_CRJ_col_c",     "Cash Receipts - Collection Credit Column 1 Control Account",        "",                                          "text",          "control",    ""],
        ["journal_columnCredit2_CRJ_col",       "Cash Receipts - Collection Credit Column 2",                        "",                                          "text",          "journal",    ""],
        ["journal_columnCredit2_CRJ_col_s",     "Cash Receipts - Collection Credit Column 2 Special Account",        "",                                          "text",          "special",    ""],
        ["journal_columnCredit2_CRJ_col_c",     "Cash Receipts - Collection Credit Column 2 Control Account",        "",                                          "text",          "control",    ""],
        ["journal_columnCredit3_CRJ_col",       "Cash Receipts - Collection Credit Column 3",                        "",                                          "text",          "journal",    ""],
        ["journal_columnCredit3_CRJ_col_s",     "Cash Receipts - Collection Credit Column 3 Special Account",        "",                                          "text",          "special",    ""],
        ["journal_columnCredit3_CRJ_col_c",     "Cash Receipts - Collection Credit Column 3 Control Account",        "",                                          "text",          "control",    ""],
        ["journal_columnDebit_CRJ_dep",         "Cash Receipts - Deposit Debit Column",                              "",                                          "text",          "journal",    ""],
        ["journal_columnDebit_CRJ_dep_s",       "Cash Receipts - Deposit Debit Column Special Account",              "",                                          "text",          "special",    ""],
        ["journal_columnDebit_CRJ_dep_c",       "Cash Receipts - Deposit Debit Column Control Account",              "",                                          "text",          "control",    ""],
        ["journal_columnCredit_CRJ_dep",        "Cash Receipts - Deposit Credit Column",                             "",                                          "text",          "journal",    ""],
        ["journal_columnCredit_CRJ_dep_s",      "Cash Receipts - Deposit Credit Column Special Account",             "",                                          "text",          "special",    ""],
        ["journal_columnCredit_CRJ_dep_c",      "Cash Receipts - Deposit Credit Column Control Account",             "",                                          "text",          "control",    ""],
        ["journal_columnCredit1_CDJ",           "Cash Disbursement - Credit Column 1",                               "",                                          "text",          "journal",    ""],
        ["journal_columnCredit1_CDJ_s",         "Cash Disbursement - Credit Column 1 Special Account",               "",                                          "text",          "special",    ""],
        ["journal_columnCredit1_CDJ_c",         "Cash Disbursement - Credit Column 1 Control Account",               "",                                          "text",          "control",    ""],
        ["journal_columnCredit2_CDJ",           "Cash Disbursement - Credit Column 2",                               "",                                          "text",          "journal",    ""],
        ["journal_columnCredit2_CDJ_s",         "Cash Disbursement - Credit Column 2 Special Account",               "",                                          "text",          "special",    ""],
        ["journal_columnCredit2_CDJ_c",         "Cash Disbursement - Credit Column 2 Control Account",               "",                                          "text",          "control",    ""],
        ["journal_columnDebit1_CDJ",            "Cash Disbursement - Debit Column 1",                                "",                                          "text",          "journal",    ""],
        ["journal_columnDebit1_CDJ_s",          "Cash Disbursement - Debit Column 1 Special Account",                "",                                          "text",          "special",    ""],
        ["journal_columnDebit1_CDJ_c",          "Cash Disbursement - Debit Column 1 Control Account",                "",                                          "text",          "control",    ""],
        ["journal_columnDebit2_CDJ",            "Cash Disbursement - Debit Column 2",                                "",                                          "text",          "journal",    ""],
        ["journal_columnDebit2_CDJ_s",          "Cash Disbursement - Debit Column 2 Special Account",                "",                                          "text",          "special",    ""],
        ["journal_columnDebit2_CDJ_c",          "Cash Disbursement - Debit Column 2 Control Account",                "",                                          "text",          "control",    ""],
        ["journal_columnDebit3_CDJ",            "Cash Disbursement - Debit Column 3",                                "",                                          "text",          "journal",    ""],
        ["journal_columnDebit3_CDJ_s",          "Cash Disbursement - Debit Column 3 Special Account",                "",                                          "text",          "special",    ""],
        ["journal_columnDebit3_CDJ_c",          "Cash Disbursement - Debit Column 3 Control Account",                "",                                          "text",          "control",    ""],
        ["journal_columnDebit4_CDJ",            "Cash Disbursement - Debit Column 4",                                "",                                          "text",          "journal",    ""],
        ["journal_columnDebit4_CDJ_s",          "Cash Disbursement - Debit Column 4 Special Account",                "",                                          "text",          "special",    ""],
        ["journal_columnDebit4_CDJ_c",          "Cash Disbursement - Debit Column 4 Control Account",                "",                                          "text",          "control",    ""],
        ["journal_columnCredit1_CKDJ",          "Check Disbursement - Credit Column 1",                              "",                                          "text",          "journal",    ""],
        ["journal_columnCredit1_CKDJ_s",        "Check Disbursement - Credit Column 1 Special Account",              "",                                          "text",          "special",    ""],
        ["journal_columnCredit1_CKDJ_c",        "Check Disbursement - Credit Column 1 Control Account",              "",                                          "text",          "control",    ""],
        ["journal_columnCredit2_CKDJ",          "Check Disbursement - Credit Column 2",                              "",                                          "text",          "journal",    ""],
        ["journal_columnCredit2_CKDJ_s",        "Check Disbursement - Credit Column 2 Special Account",              "",                                          "text",          "special",    ""],
        ["journal_columnCredit2_CKDJ_c",        "Check Disbursement - Credit Column 2 Control Account",              "",                                          "text",          "control",    ""],
        ["journal_columnDebit1_CKDJ",           "Check Disbursement - Debit Column 1",                               "",                                          "text",          "journal",    ""],
        ["journal_columnDebit1_CKDJ_s",         "Check Disbursement - Debit Column 1 Special Account",               "",                                          "text",          "special",    ""],
        ["journal_columnDebit1_CKDJ_c",         "Check Disbursement - Debit Column 1 Control Account",               "",                                          "text",          "control",    ""],
        ["journal_columnDebit2_CKDJ",           "Check Disbursement - Debit Column 2",                               "",                                          "text",          "journal",    ""],
        ["journal_columnDebit2_CKDJ_s",         "Check Disbursement - Debit Column 2 Special Account",               "",                                          "text",          "special",    ""],
        ["journal_columnDebit2_CKDJ_c",         "Check Disbursement - Debit Column 2 Control Account",               "",                                          "text",          "control",    ""],
        ["journal_columnDebit3_CKDJ",           "Check Disbursement - Debit Column 3",                               "",                                          "text",          "journal",    ""],
        ["journal_columnDebit3_CKDJ_s",         "Check Disbursement - Debit Column 3 Special Account",               "",                                          "text",          "special",    ""],
        ["journal_columnDebit3_CKDJ_c",         "Check Disbursement - Debit Column 3 Control Account",               "",                                          "text",          "control",    ""],
        ["journal_columnDebit4_CKDJ",           "Check Disbursement - Debit Column 4",                               "",                                          "text",          "journal",    ""],
        ["journal_columnDebit4_CKDJ_s",         "Check Disbursement - Debit Column 4 Special Account",               "",                                          "text",          "special",    ""],
        ["journal_columnDebit4_CKDJ_c",         "Check Disbursement - Debit Column 4 Control Account",               "",                                          "text",          "control",    ""],
        ["journal_columnCredit1_LJ",            "Liquidation - Credit Column 1",                                     "",                                          "text",          "journal",    ""],
        ["journal_columnCredit1_LJ_s",          "Liquidation - Credit Column 1 Special Account",                     "",                                          "text",          "special",    ""],
        ["journal_columnCredit1_LJ_c",          "Liquidation - Credit Column 1 Control Account",                     "",                                          "text",          "control",    ""],
        ["journal_columnCredit2_LJ",            "Liquidation - Credit Column 2",                                     "",                                          "text",          "journal",    ""],
        ["journal_columnCredit2_LJ_s",          "Liquidation - Credit Column 2 Special Account",                     "",                                          "text",          "special",    ""],
        ["journal_columnCredit2_LJ_c",          "Liquidation - Credit Column 2 Control Account",                     "",                                          "text",          "control",    ""],
        ["journal_columnDebit1_LJ",             "Liquidation - Debit Column 1",                                      "",                                          "text",          "journal",    ""],
        ["journal_columnDebit1_LJ_s",           "Liquidation - Debit Column 1 Special Account",                      "",                                          "text",          "special",    ""],
        ["journal_columnDebit1_LJ_c",           "Liquidation - Debit Column 1 Control Account",                      "",                                          "text",          "control",    ""],
        ["journal_columnDebit2_LJ",             "Liquidation - Debit Column 2",                                      "",                                          "text",          "journal",    ""],
        ["journal_columnDebit2_LJ_s",           "Liquidation - Debit Column 2 Special Account",                      "",                                          "text",          "special",    ""],
        ["journal_columnDebit2_LJ_c",           "Liquidation - Debit Column 2 Control Account",                      "",                                          "text",          "control",    ""],
        ["journal_columnDebit3_LJ",             "Liquidation - Debit Column 3",                                      "",                                          "text",          "journal",    ""],
        ["journal_columnDebit3_LJ_s",           "Liquidation - Debit Column 3 Special Account",                      "",                                          "text",          "special",    ""],
        ["journal_columnDebit3_LJ_c",           "Liquidation - Debit Column 3 Control Account",                      "",                                          "text",          "control",    ""],
        ["journal_columnDebit4_LJ",             "Liquidation - Debit Column 4",                                      "",                                          "text",          "journal",    ""],
        ["journal_columnDebit4_LJ_s",           "Liquidation - Debit Column 4 Special Account",                      "",                                          "text",          "special",    ""],
        ["journal_columnDebit4_LJ_c",           "Liquidation - Debit Column 4 Control Account",                      "",                                          "text",          "control",    ""],
        ["settings_accounting_start",           "Accounting Date Start",                                             "",                                          "date",          "setup",      "Start of accounting"],
        ["settings_accounting_end",             "End of Reporting Date",                                             "",                                          "date2",         "setup",      "End of reporting period"],
        ["settings_date_locked",                "Date Locked Transaction",                                           "",                                          "date",          "setup",      "Set date locked"],
        ["settings_oci_enabled",                "Other Comprehensive Income",                                        "",                                          "boolean",       "setup",      "Enable OCI"],
        ["settings_inventory_system",           "Inventory System",                                                  "perpetual",                                 "select",        "config",     "Set inventory costing method"],
        ["string_asset",                        "Assets",                                                            "Assets",                                    "text",          "report",     "Rename Report Group"],
        ["string_liability",                    "Liabilities",                                                       "Liabilities",                               "text",          "report",     "Rename Report Group"],
        ["string_equity",                       "Equity",                                                            "Equity",                                    "text",          "report",     "Rename Report Group"],
        ["string_pl",                           "Revenue",                                                           "Revenue",                                   "text",          "report",     "Rename Report Group"],
        ["string_oci",                          "Other Comprehensive Income",                                        "Other Comprehensive Income",                "text",          "report",     "Rename Report Group"],
        ["string_operating",                    "Operating Cash Flows",                                              "Operating Cash Flows",                      "text",          "report",     "Rename Cash Flow Group"],
        ["string_investing",                    "Investing Cash Flows",                                              "Investing Cash Flows",                      "text",          "report",     "Rename Cash Flow Group"],
        ["string_financing",                    "Financing Cash Flows",                                              "Financing Cash Flows",                      "text",          "report",     "Rename Cash Flow Group"],
        ["string_report_position",              "Statement of Financial Positon",                                    "Statement of Financial Position",           "text",          "config",     "Rename Report"],
        ["string_report_position_prefix",       "Financial Position Date Prefix",                                    "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_performance",           "Statement of Financial Performance",                                "Statement of Financial Performance",        "text",          "config",     "Rename Report"],
        ["string_report_performance_prefix",    "Financial Performance Date Prefix",                                 "For the period ended",                      "text",          "config",     "Set date prefix"],
        ["string_report_equity",                "Statement of Changes in Equity",                                    "Statement of Changes in Equity",            "text",          "config",     "Rename Report"],
        ["string_report_equity_prefix",         "Equity Date Prefix",                                                "For the period ended",                      "text",          "config",     "Set date prefix"],
        ["string_report_cashflow",              "Statement of Cash Flows",                                           "Statement of Cash Flows",                   "text",          "config",     "Rename Report"],
        ["string_report_cashflow_prefix",       "Cashflow Date Prefix",                                              "For the period ended",                      "text",          "config",     "Set date prefix"],
        ["string_report_notes",                 "Notes to Financial Statements",                                     "Notes to Financial Statements",             "text",          "config",     "Rename Report"],
        ["string_report_notes_prefix",          "Notes Date Prefix",                                                 "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_jev",                   "Journal Entry Voucher",                                             "Journal Entry Voucher",                     "text",          "config",     "Rename Report"],
        ["string_report_journal",               "Journals",                                                          "Journals",                                  "text",          "config",     "Rename Report"],
        ["string_report_journal_prefix",        "Journal Date Prefix",                                               "For the period ended",                      "text",          "config",     "Set date prefix"],
        ["string_report_ledger",                "Ledgers",                                                           "General Ledger",                            "text",          "config",     "Rename Report"],
        ["string_report_ledger_prefix_p",       "Ledger Date Prefix (Permanent Accounts)",                           "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_ledger_prefix_n",       "Ledger Date Prefix (Nominal Accounts)",                             "For the period ended",                      "text",          "config",     "Set date prefix"],
        ["string_report_tax",                   "Tax Type",                                                          "Tax Ledger",                                "text",          "config",     "Rename Report"],
        ["string_report_tax_prefix",            "Tax Date Prefix",                                                   "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_subsidiary",            "Subsidiaries",                                                      "Subsidiary Ledger",                         "text",          "config",     "Rename Report"],
        ["string_report_subsidiary_prefix",     "Subsidiary Date Prefix",                                            "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_inventory",             "Inventories",                                                       "Inventory Ledger",                          "text",          "config",     "Rename Report"],
        ["string_report_inventory_prefix",      "Inventories Date Prefix",                                           "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_property",              "Properties",                                                        "Property Ledger",                           "text",          "config",     "Rename Report"],
        ["string_report_property_prefix",       "Property Date Prefix",                                              "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_property_inv",          "Investment Properties",                                             "Investment Property Ledger",                "text",          "config",     "Rename Report"],
        ["string_report_property_inv_prefix",   "Investment Property Date Prefix",                                   "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_intangible",            "Intangible Properties",                                             "Intangible Property Ledger",                "text",          "config",     "Rename Report"],
        ["string_report_intangible_prefix",     "Intangible Date Prefix",                                            "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_bio",                   "Biological Assets",                                                 "Biological Assets Ledger",                  "text",          "config",     "Rename Report"],
        ["string_report_bio_prefix",            "Biological Date Prefix",                                            "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_progress",              "Construction in Progress Assets",                                   "Biological Assets Ledger",                  "text",          "config",     "Rename Report"],
        ["string_report_progress_prefix",       "Construction in Progress Date Prefix",                              "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_others",                "Other Property Assets",                                             "Other Property Assets Ledger",              "text",          "config",     "Rename Report"],
        ["string_report_others_prefix",         "Other Property Assets Date Prefix",                                 "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_tb",                    "Trial Balance",                                                     "Trial Balance",                             "text",          "config",     "Rename Report"],
        ["string_report_tb_prefix",             "Trial Balance Date prefix",                                         "As of",                                     "text",          "config",     "Set date prefix"],
        ["string_report_accountable",           "Accountability Summary",                                            "Accountability Summary",                    "text",          "config",     "Rename Report"],
        ["string_report_accountable_prefix",    "Accountability Summary Date prefix",                                "As of",                                     "text",          "config",     "Set date prefix"],
        ["form_jev",                            "Journal Entry Voucher",                                             "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_ledger",                         "General Ledger",                                                    "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_general",                        "General Journal",                                                   "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_liquidation",                    "Special Journal - Liquidation",                                     "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_cash",                           "Special Journal - Cash",                                            "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_check",                          "Special Journal - Check",                                           "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_collection",                     "Special Journal - Collection",                                      "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_trial",                          "Trial Balance",                                                     "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_position",                       "Financial Position",                                                "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_performance",                    "Financial Performance",                                             "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_equity",                         "Net Assets",                                                        "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_cashflow",                       "Cashflows",                                                         "",                                          "select",        "config",     "Select form to be used for printing"],
        ["form_notes",                          "Notes to Financial Statements",                                     "",                                          "select",        "config",     "Select form to be used for printing"],
    ]
]

@receiver(post_save, sender=Entity)
def create_default_settings(sender, instance, created, **kwargs):
    if not created:
        return

    bulk = []
    for conf in DEFAULT_ENTITY_SETTINGS:
        bulk.append(
            Settings(
                entity=instance,
                settings_id=conf["settings_id"],
                settings_name=conf["settings_name"],
                settings_value=conf["settings_value"],
                settings_type=conf["settings_type"],
                settings_selection=conf["settings_selection"],
                settings_explanation=conf["settings_explanation"],
            )
        )
    Settings.objects.bulk_create(bulk)

ENTITY_PERMISSIONS = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                                   label]
        ["entity_view",                            "Entity - View"],
        ["logs_view",                              "Entity Logs - View"],
        ["journal_view",                           "Journal - View"],
        ["journal_add_collection",                 "Journal - Add Collection and Deposits"],
        ["journal_add_regular",                    "Journal - Add Disbursements and General Transactions"],
        ["journal_add_import",                     "Journal - Import"],
        ["journal_approve",                        "Journal - Approve"],
        ["journal_review",                         "Journal - Review"],
        ["journal_unlock",                         "Journal - Unlock"],
        ["journal_edit",                           "Journal - Edit"],
        ["journal_print",                          "Journal - Print"],
        ["journal_delete",                         "Journal - Delete"],
        ["merge_data",                             "Merge Data"],
        # ["receipts_view",                          "Receipts - View"],
        # ["receipts_add",                           "Receipts - Add"],
        # ["receipts_edit",                          "Receipts - Edit"],
        # ["receipts_delete",                        "Receipts - Delete"],
        ["supporting_view",                        "Supporting - View"],
        ["supporting_add",                         "Supporting - Add"],
        ["supporting_edit",                        "Supporting - Edit"],
        ["supporting_delete",                      "Supporting - Delete"],
        ["budget_view",                            "Budget - View"],
        ["budget_add",                             "Budget - Add"],
        ["budget_edit",                            "Budget - Edit"],
        ["budget_delete",                          "Budget - Delete"],
        ["budget_entries_view",                    "Budget Entries - View"],
        ["budget_entries_add",                     "Budget Entries - Add"],
        ["budget_entries_edit",                    "Budget Entries - Edit"],
        ["ledger_view",                            "Ledger - View"],
        ["tax_view",                               "Tax Ledger - View"],
        ["field_import",                           "Field Import"],
        ["subsidiary_view",                        "Subsidiary - View"],
        ["subsidiary_add",                         "Subsidiary - Add"],
        ["subsidiary_edit",                        "Subsidiary - Edit"],
        ["subsidiary_delete",                      "Subsidiary - Delete"],
        ["inventory_view",                         "Inventory - View"],
        ["inventory_add",                          "Inventory - Add"],
        ["inventory_edit",                         "Inventory - Edit"],
        ["inventory_delete",                       "Inventory - Delete"],
        ["property_view",                          "Property - View"],
        ["property_add",                           "Property - Add"],
        ["property_edit",                          "Property - Edit"],
        ["property_delete",                        "Property - Delete"],
        ["property_inv_view",                      "Investment Property - View"],
        ["property_inv_add",                       "Investment Property - Add"],
        ["property_inv_edit",                      "Investment Property - Edit"],
        ["property_inv_delete",                    "Investment Property - Delete"],
        ["intangible_view",                        "Intangible Assets - View"],
        ["intangible_add",                         "Intangible Assets - Add"],
        ["intangible_edit",                        "Intangible Assets - Edit"],
        ["intangible_delete",                      "Intangible Assets - Delete"],
        ["bio_view",                               "Biological Assets - View"],
        ["bio_add",                                "Biological Assets - Add"],
        ["bio_edit",                               "Biological Assets - Edit"],
        ["bio_delete",                             "Biological Assets - Delete"],
        ["progress_view",                          "Construction in Progress - View"],
        ["progress_add",                           "Construction in Progress - Add"],
        ["progress_edit",                          "Construction in Progress - Edit"],
        ["progress_delete",                        "Construction in Progress - Delete"],
        ["others_view",                            "Other Assets - View"],
        ["others_add",                             "Other Assets - Add"],
        ["others_edit",                            "Other Assets - Edit"],
        ["others_delete",                          "Other Assets - Delete"],
        ["report_view",                            "Reports - View"],
        ["report_print",                           "Reports - Print"],
        ["report_tb_view",                         "Trial Balance - View"],
        ["report_pos_view",                        "Financial Position - View"],
        ["report_per_view",                        "Financial Performance - View"],
        ["report_eq_view",                         "Changes in Equity - View"],
        ["report_cf_view",                         "Cash Flow - View"],
        ["report_nfs_view",                        "Notes to FS - View"],
        ["bank_recon_view",                        "Bank Reconcilation - View"],
        ["bank_recon_add",                         "Bank Reconcilation Entries - Add"],
        ["bank_recon_edit",                        "Bank Reconcilation Entries - Edit"],
        ["bank_recon_delete",                      "Bank Reconcilation Entries - Delete"],
        ["bank_statement_import",                  "Bank Statement - Import"],
        ["form_view",                              "Forms - View"],
        ["form_add",                               "Forms - Add"],
        ["form_edit",                              "Forms - Edit"],
        ["form_delete",                            "Forms - Delete"],
        ["form_reorder",                           "Forms - Reorder"],
        ["chart_view",                             "Chart of Accounts - View"],
        ["group_add",                              "Chart of Accounts (GROUP) - Add"],
        ["group_edit",                             "Chart of Accounts (GROUP) - Edit"],
        ["group_delete",                           "Chart of Accounts (GROUP) - Delete"],
        ["account_add",                            "Chart of Accounts (ACCOUNT) - Add"],
        ["account_edit",                           "Chart of Accounts (ACCOUNT) - Edit"],
        ["account_delete",                         "Chart of Accounts (ACCOUNT) - Delete"],
        ["cashflow_view",                          "Cashflows - View"],
        ["cashflow_add",                           "Cashflows - Add"],
        ["cashflow_edit",                          "Cashflows - Edit"],
        ["cashflow_delete",                        "Cashflows - Delete"],
        ["name_view",                              "Names - View"],
        ["accountable_view",                       "Accountability - View"],
        ["setup_view",                             "Setup View"],
        ["setup_bank_view",                        "Setup Banks - View"],
        ["setup_bank_add",                         "Setup Banks - Add"],
        ["setup_bank_edit",                        "Setup Banks - Edit"],
        ["setup_bank_delete",                      "Setup Banks - Delete"],
        ["setup_fund_view",                        "Setup Funds - View"],
        ["setup_fund_add",                         "Setup Funds - Add"],
        ["setup_fund_edit",                        "Setup Funds - Edit"],
        ["setup_fund_delete",                      "Setup Funds - Delete"],
        ["setup_special_view",                     "Setup Special Accounts - View"],
        ["setup_special_add",                      "Setup Special Accounts - Add"],
        ["setup_special_edit",                     "Setup Special Accounts - Edit"],
        ["setup_special_delete",                   "Setup Special Accounts - Delete"],
        ["setup_cutoff_view",                      "Setup Cutoffs - View"],
        ["setup_cutoff_add",                       "Setup Cutoffs - Add"],
        ["setup_cutoff_edit",                      "Setup Cutoffs - Edit"],
        ["setup_cutoff_delete",                    "Setup Cutoffs - Delete"],
        ["setup_office_view",                      "Setup Offices - View"],
        ["setup_office_add",                       "Setup Offices - Add"],
        ["setup_office_edit",                      "Setup Offices - Edit"],
        ["setup_office_delete",                    "Setup Offices - Delete"],
        ["setup_tax_view",                         "Setup Tax - View"],
        ["setup_tax_add",                          "Setup Tax - Add"],
        ["setup_tax_edit",                         "Setup Tax - Edit"],
        ["setup_tax_delete",                       "Setup Tax - Delete"],
        ["setup_transaction_view",                 "Setup Transactions - View"],
        ["setup_transaction_add",                  "Setup Transactions - Add"],
        ["setup_transaction_edit",                 "Setup Transactions - Edit"],
        ["setup_transaction_delete",               "Setup Transactions - Delete"],
        ["setup_document_view",                    "Setup Documents - View"],
        ["setup_document_add",                     "Setup Documents - Add"],
        ["setup_document_edit",                    "Setup Documents - Edit"],
        ["setup_document_delete",                  "Setup Documents - Delete"],
        ["setup_beginning_view",                   "Setup Beginning Balances - View"],
        ["setup_beginning_add",                    "Setup Beginning Balances - Add"],
        ["setup_beginning_edit",                   "Setup Beginning Balances - Edit"],
        ["setup_beginning_delete",                 "Setup Beginning Balances - Delete"],
        ["settings_view",                          "Settings - View"],
        ["settings_edit",                          "Settings - Edit"],
        ["bypass_locked_date",                     "Modify locked date"],
        ["approved_edit",                          "Modify approved transaction"],
    ]
]

MAIN_PERMISSIONS = [
    dict(zip(
        ("type",
         "label"),
         row
    ))
    for row in [
        #[type,                                   label]
        ["admin_view",                             "Admin - View"],
        ["user_view",                              "Users - View"],
        ["user_add",                               "Users - Add"],
        ["user_toggle",                            "Users - Toggle"],
        ["user_logout",                            "Users - Logout"],
        ["user_reset",                             "Users - Reset"],
        ["user_edit",                              "Users - Edit"],
        ["user_permission",                        "Users - Edit Permissions"],
        ["user_delete",                            "Users - Delete"],
        ["ip_view",                                "IP - View"],
        ["ip_toggle",                              "IP - Toggle"],
        ["main_view",                              "Entity - View"],
        ["main_add",                               "Entity - Add"],
        ["main_edit",                              "Entity - Edit"],
        ["main_permission",                        "Entity - Edit Permissions"],
        ["main_delete",                            "Entity - Delete"],
        ["storage_view",                           "Storage - View"],
        ["storage_add",                            "Storage - Add"],
        ["storage_delete",                         "Storage - Toggle"],
    ]
]