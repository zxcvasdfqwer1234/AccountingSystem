from django import forms
from ..models import Budget_accounts

class budget_add(forms.ModelForm):
    period = forms.CharField(label="Period", max_length=255, required=False,error_messages={
        "max_length": "Period is too long",
    })
    category = forms.CharField(label="Category", max_length=255, required=False,error_messages={
        "max_length": "Category is too long",
    })
    date = forms.DateField(label="Date", required=False,error_messages={
    })
    code = forms.CharField(label="Code", max_length=255, required=False,error_messages={
        "max_length": "Code is too long",
    })
    name = forms.CharField(label="Name", max_length=255, required=False,error_messages={
        "max_length": "Name is too long",
    })
    reference = forms.CharField(label="Reference", max_length=255, required=False,error_messages={
        "max_length": "Reference is too long",
    })
    amount = forms.CharField(label="Amount", max_length=20, required=False,error_messages={
        "max_length": "Amount is too long",
    })

    class Meta:
        model = Budget_accounts
        fields = []

    def clean(self):
        cleaned = super().clean()
        mapped = {
            "budget_period" : cleaned.get("period"),
            "budget_category" : cleaned.get("category"),
            "budget_date" : cleaned.get("date"),
            "budget_code" : cleaned.get("code"),
            "budget_name" : cleaned.get("name"),
            "budget_reference" : cleaned.get("reference"),
            "budget_amount" : cleaned.get("amount")
        }

        self.mapped_data = mapped
        return cleaned

class budget_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, budget, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.budget = budget

    def clean_confirm(self):
        confirm = self.cleaned_data["confirm"].strip()
        expected = "DELETE"
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. Budget not deleted")
        return confirm