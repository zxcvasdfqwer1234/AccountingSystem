from django import forms
from ..models import Charts_accounts,Charts_groups,Charts_subs

class chart_group_add(forms.ModelForm):
    name = forms.CharField(label="Group Name", max_length=255, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    code = forms.CharField(label="Group Code", max_length=255, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })

    class Meta:
        model = Charts_groups
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "group_name" : cleaned.get("name"),
            "group_code" : cleaned.get("code"),
        }

        self.mapped_data = mapped
        return cleaned

class chart_group_remove(forms.Form):
    confirm = forms.CharField(label="Confirmation", max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, group, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.group = group
        
    def clean_confirm(self):
        value = self.cleaned_data["confirm"]
        expected = self.group.group_name
        if value != expected:
            raise forms.ValidationError("Confirmation mismatch. Group not deleted")
        return value


class chart_account_add(forms.ModelForm):
    name = forms.CharField(label="Account Name", max_length=255, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    code = forms.CharField(label="Account Code", max_length=255, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    code_alt = forms.CharField(label="Account Alternate Code", max_length=255, required=False,error_messages={
        "max_length": "Alternate code is too long",
    })
    description = forms.CharField(label="Account Description",widget=forms.Textarea, required=False)

    class Meta:
        model = Charts_accounts
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "account_name" : cleaned.get("name"),
            "account_code" : cleaned.get("code"),
            "account_code_alt" : cleaned.get("code_alt"),
            "account_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned

class chart_account_remove(forms.Form):
    confirm = forms.CharField(label="Confirmation", max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, account, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.account = account
        
    def clean_confirm(self):
        value = self.cleaned_data["confirm"]
        expected = self.account.account_name
        if value != expected:
            raise forms.ValidationError("Confirmation mismatch. Account not deleted")
        return value

class chart_sub_account_add(forms.ModelForm):
    name = forms.CharField(label="Name", max_length=255, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })
    code = forms.CharField(label="Code", max_length=255, required=True,error_messages={
        "max_length": "Code is too long",
        "required": "Code is required",
    })
    description = forms.CharField(label="Description",widget=forms.Textarea, required=False)

    class Meta:
        model = Charts_subs
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "sub_name" : cleaned.get("name"),
            "sub_code" : cleaned.get("code"),
            "sub_description" : cleaned.get("description")
        }

        self.mapped_data = mapped
        return cleaned
    

class chart_sub_account_remove(forms.Form):
    confirm = forms.CharField(label="Confirmation", max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, sub, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sub = sub
        
    def clean_confirm(self):
        value = self.cleaned_data["confirm"]
        expected = self.sub.sub_name
        if value != expected:
            raise forms.ValidationError("Confirmation mismatch. Sub account category not deleted")
        return value