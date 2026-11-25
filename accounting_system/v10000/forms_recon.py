from django import forms
from ..models import Transactions_recon

class recon_add(forms.ModelForm):
    date = forms.DateField(label="Date", required=False,error_messages={
    })
    date_cleared = forms.DateField(label="Date Cleared", required=False,error_messages={
    })
    check = forms.CharField(label="Check / Deposit Number", max_length=255, required=False,error_messages={
        "max_length": "Check / Deposit Number is too long",
    })
    name = forms.CharField(label="Payee", max_length=255, required=False,error_messages={
        "max_length": "Payee is too long",
    })
    reference = forms.CharField(label="Reference", max_length=255, required=False,error_messages={
        "max_length": "Reference is too long",
    })
    particulars = forms.CharField(label="Particulars", max_length=255, required=False,error_messages={
        "max_length": "Particulars is too long",
    })
    other = forms.CharField(label="Other Info", max_length=255, required=False,error_messages={
        "max_length": "Other info is too long",
    })
    debit = forms.CharField(label="Debit", max_length=20, required=False,error_messages={
        "max_length": "Debit is too long",
    })
    credit = forms.CharField(label="Credit", max_length=20, required=False,error_messages={
        "max_length": "Credit is too long",
    })

    class Meta:
        model = Transactions_recon
        fields = []

    def clean(self):
        cleaned = super().clean()
        mapped = {
            "recon_date" : cleaned.get("date"),
            "recon_name": cleaned.get("name"),
            "recon_date_cleared" : cleaned.get("date_cleared"),
            "recon_check" : cleaned.get("check"),
            # "recon_reference" : cleaned.get("reference"),
            "recon_particulars" : cleaned.get("particulars"),
            "recon_others" : cleaned.get("other"),
            "recon_debit" : cleaned.get("debit"),
            "recon_credit" : cleaned.get("credit"),
        }

        self.mapped_data = mapped
        return cleaned

class recon_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, recon, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.recon = recon

    def clean_confirm(self):
        confirm = self.cleaned_data["confirm"].strip()
        expected = "DELETE"
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. Recon entry not deleted")
        return confirm