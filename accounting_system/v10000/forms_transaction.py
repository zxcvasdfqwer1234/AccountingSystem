from django import forms

class form_budget_new(forms.Form):
    obr = forms.CharField(required=False)

class form_transaction_new(forms.Form):
    book = forms.CharField(required=True)

class form_transaction_collection_new(forms.Form):
    date = forms.DateField(required=True)
    fund = forms.CharField(required=True,max_length=255)
    book = forms.CharField(required=True,max_length=255)
    jev = forms.CharField(required=True,max_length=255)
    ref = forms.CharField(required=False,max_length=255)
    cash = forms.CharField(required=False,max_length=255)
    imported = forms.CharField(required=False,max_length=255)

class form_transaction_beginning_new(forms.Form):
    fund = forms.CharField(required=True,max_length=255)
    book = forms.CharField(required=True,max_length=255)
    particulars = forms.CharField(required=False,widget=forms.Textarea)
    imported = forms.CharField(required=False,max_length=255)

class form_transaction_regular_new(forms.Form):
    date = forms.DateField(required=True)
    fund = forms.CharField(required=True,max_length=255)
    book = forms.CharField(required=True,max_length=255)
    transaction = forms.CharField(required=False,max_length=255)
    jev = forms.CharField(required=True,max_length=255)
    ref = forms.CharField(required=False,max_length=255)
    check = forms.CharField(required=False,max_length=255)
    cash = forms.CharField(required=False,max_length=255)
    obr = forms.CharField(required=False,max_length=255)
    office = forms.CharField(required=False,max_length=255)
    name = forms.CharField(required=False,max_length=255)
    particulars = forms.CharField(required=False,widget=forms.Textarea)
    imported = forms.CharField(required=False,max_length=255)

class form_transaction_regular_entry_new(forms.Form):
    id = forms.CharField(required=True)
    special = forms.CharField(required=False)
    account = forms.CharField(required=True)
    debit = forms.DecimalField(required=False, max_digits=20, decimal_places=2)
    credit = forms.DecimalField(required=False, max_digits=20, decimal_places=2)

class form_transaction_budget(forms.Form):
    id = forms.CharField(required=True)
    budget = forms.CharField(required=True)
    amount = forms.DecimalField(required=False, max_digits=20, decimal_places=2)

class form_transaction_attachment(forms.Form):
    id = forms.CharField(required=True)
    attachment = forms.CharField(required=True)
    reference = forms.CharField(required=False,max_length=255)
     
def make_entry_form(entry_dict):
    form = form_transaction_regular_entry_new(data=entry_dict)

    for key in entry_dict.keys():
        if key not in form.fields:
            form.fields[key] = forms.CharField(required=False)

    return form

def make_budget_form(entry_dict):
    form = form_transaction_budget(data=entry_dict)

    for key in entry_dict.keys():
        if key not in form.fields:
            form.fields[key] = forms.CharField(required=False)

    return form

def make_attachment_form(entry_dict):
    form = form_transaction_attachment(data=entry_dict)

    for key in entry_dict.keys():
        if key not in form.fields:
            form.fields[key] = forms.CharField(required=False)

    return form

class form_transaction_delete(forms.Form):
    confirm = forms.CharField(label="Confirm Delete", required=True,error_messages={
        "required": "Confirmation is required"
    })

    def __init__(self, account, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.account = account
        
    def clean_confirm(self):
        value = self.cleaned_data["confirm"]
        expected = "DELETE"
        if value != expected:
            raise forms.ValidationError("Confirmation mismatch. Transaction not deleted")
        return value
