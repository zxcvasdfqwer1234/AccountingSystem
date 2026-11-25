from django import forms
from ..models import Charts_cashflows

class chart_cashflow_add(forms.ModelForm):
    name = forms.CharField(label="Cash Flow Name", max_length=255, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    code = forms.CharField(label="Cash Flow Code", max_length=255, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })

    class Meta:
        model = Charts_cashflows
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "cashflow_name" : cleaned.get("name"),
            "cashflow_code" : cleaned.get("code")
        }

        self.mapped_data = mapped
        return cleaned

class chart_cashflow_remove(forms.Form):
    confirm = forms.CharField(label="Confirmation", max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, cashflow, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cashflow = cashflow

    def clean_confirm(self):
        confirm = self.cleaned_data['confirm'].strip()
        expected = self.cashflow.cashflow_name
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. Cashflow not deleted")
        return confirm