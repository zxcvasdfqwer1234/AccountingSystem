from django import forms
from datetime import datetime
import re

class settings_update(forms.Form):
    value = forms.CharField(required=False)

    def __init__(self, *args, **kwargs):
        self.settings_obj = kwargs.pop('settings_obj', None)
        self.entity = kwargs.pop('entity', None)
        super().__init__(*args, **kwargs)

    def clean_value(self):
        value = self.cleaned_data['value'].strip()
        
        def validate_iso_date():
            try:
                return datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                raise forms.ValidationError(
                    f"Invalid date for {self.settings_obj.settings_name}. Expected format YYYY-MM-DD"
                )

        if self.settings_obj.settings_id == 'settings_accounting_end':
            if not value:
                return value
            if not re.fullmatch(r'^\d{2}-\d{2}$', value):
                raise forms.ValidationError(
                    f"Invalid format for {self.settings_obj.settings_name}"
                )
            try:
                datetime.strptime(f"2000-{value}", "%Y-%m-%d")
            except ValueError:
                    raise forms.ValidationError(
                        f"Invalid date for {self.settings_obj.settings_name}. Please enter a valid MM-DD"
                    )

        if self.settings_obj.settings_id == "settings_accounting_start":
            if not value:
                return value
            validate_iso_date()

        if self.settings_obj.settings_id == "settings_date_locked":
            if not value:
                return value
            validate_iso_date()

        if self.settings_obj.settings_id == 'settings_oci_enabled':
            if value not in ["true", "false"]: 
                raise forms.ValidationError( f"{self.settings_obj.settings_name} must be 'enabled' or 'disabled'" )
            if not value == "true":
                if self.entity.accounts.filter(account_type='oci').exists():
                    raise forms.ValidationError(
                        "Remove existing OCI in the chart of accounts first to disable other comprehensive income"
                    )
        return value
