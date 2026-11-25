from django import forms
from ..models import Setup_banks,Setup_funds,Setup_specials,Setup_offices,Setup_cutoffs,Setup_taxes,Setup_transactions,Setup_documents

class setup_bank_add(forms.ModelForm):
    name = forms.CharField(max_length=255, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    code = forms.CharField(max_length=255, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    account = forms.CharField(max_length=255, required=False,error_messages={
        "max_length": "Account number is too long",
    })
    branch = forms.CharField(max_length=255, required=False,error_messages={
        "max_length": "Branch name is too long",
    })
    abbrv = forms.CharField(max_length=255, required=False,error_messages={
        "max_length": "Abbreviated name is too long",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)


    class Meta:
        model = Setup_banks
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "bank_name" : cleaned.get("name"),
            "bank_code" : cleaned.get("code"),
            "bank_account_number" : cleaned.get("account"),
            "bank_branch" : cleaned.get("branch"),
            "bank_abbrv" : cleaned.get("abbrv"),
            "bank_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned
    
class setup_fund_add(forms.ModelForm):
    code = forms.CharField(max_length=50, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    name = forms.CharField(max_length=100, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)

    class Meta:
        model = Setup_funds
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "fund_name" : cleaned.get("name"),
            "fund_code" : cleaned.get("code"),
            "fund_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned
    
class setup_special_add(forms.ModelForm):
    code = forms.CharField(max_length=50, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    name = forms.CharField(max_length=100, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)

    class Meta:
        model = Setup_specials
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "special_name" : cleaned.get("name"),
            "special_code" : cleaned.get("code"),
            "special_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned


class setup_office_add(forms.ModelForm):
    code = forms.CharField(max_length=50, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    name = forms.CharField(max_length=100, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    incharge = forms.CharField(max_length=100, required=False,error_messages={
        "max_length": "In charge is too long",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)
    
    class Meta:
        model = Setup_offices
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "office_name" : cleaned.get("name"),
            "office_code" : cleaned.get("code"),
            "office_incharge" : cleaned.get("incharge"),
            "office_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned
    
    
class setup_cutoff_add(forms.ModelForm):
    date = forms.DateField(required=True, error_messages={
        "required": "Date is required",
    })
    description = forms.CharField(widget=forms.Textarea, required=True,error_messages={
        "required": "Description is required",
    })
    
    class Meta:
        model = Setup_cutoffs
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "cutoff_date" : cleaned.get("date"),
            "cutoff_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned
    
class setup_tax_add(forms.ModelForm):
    code = forms.CharField(max_length=50, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    rate = forms.CharField(max_length=20, required=True,error_messages={
        "max_length": "Rate is too long",
        "required": "Rate is required",
    })
    name = forms.CharField(max_length=100, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)

    class Meta:
        model = Setup_taxes
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "tax_name" : cleaned.get("name"),
            "tax_code" : cleaned.get("code"),
            "tax_rate" : cleaned.get("rate"),
            "tax_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned  
    
class setup_transaction_add(forms.ModelForm):
    code = forms.CharField(max_length=50, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    name = forms.CharField(max_length=100, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)

    class Meta:
        model = Setup_transactions
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "transaction_name" : cleaned.get("name"),
            "transaction_code" : cleaned.get("code"),
            "transaction_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned
    
class setup_document_add(forms.ModelForm):
    code = forms.CharField(max_length=50, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    name = forms.CharField(max_length=100, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    description = forms.CharField(widget=forms.Textarea, required=False)

    class Meta:
        model = Setup_documents
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "document_code" : cleaned.get("code"),
            "document_name" : cleaned.get("name"),
            "document_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned