from django import forms
from ..models import Form_reports

class form_add(forms.ModelForm):
    type = forms.CharField(label="Type", max_length=255, required=True,error_messages={
        "max_length": "Text is too long",
    })
    name = forms.CharField(label="Name", max_length=255, required=False,error_messages={
        "max_length": "Text is too long",
    })
    category = forms.CharField(label="Category", max_length=255, required=False,error_messages={
        "max_length": "Text is too long",
    })
    group = forms.CharField(label="Group", max_length=255, required=False,error_messages={
        "max_length": "Text is too long",
    })
    expand = forms.CharField(label="Expand", max_length=255, required=False,error_messages={
        "max_length": "Text is too long",
    })
    note = forms.CharField(label="Note", max_length=255, required=False,error_messages={
        "max_length": "Text is too long",
    })

    class Meta:
        model = Form_reports
        fields = []

    def clean(self):
        cleaned = super().clean()
        mapped = {
            "form_type" : cleaned.get("type"),
            "form_order" : cleaned.get("order"),
            "form_name" : cleaned.get("name"),
            "form_category" : cleaned.get("category"),
            "form_group" : cleaned.get("group"),
            "form_expand" : cleaned.get("expand"),
            "form_note" : cleaned.get("note")
        }

        self.mapped_data = mapped
        return cleaned

class form_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, form, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.form = form

    def clean_confirm(self):
        confirm = self.cleaned_data["confirm"].strip()
        expected = "DELETE"
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. Form not deleted")
        return confirm