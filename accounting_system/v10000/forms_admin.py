from django import forms
from django.contrib.auth.models import User
from ..models import Profile
import re

class admin_user_username(forms.Form):
    username = forms.CharField(max_length=20,min_length=4,required=True,error_messages={
        "min_length": "Username must be 4–20 characters, letters/numbers/underscores only",
        "max_length": "Username must be 4–20 characters, letters/numbers/underscores only",
        "required": "Username is required",
    })

    def clean_username(self):
        username = self.cleaned_data.get("username").strip()
        if not re.match(r"^[a-zA-Z0-9_]{4,20}$", username):
            raise forms.ValidationError("Username must be 4–20 characters, letters/numbers/underscores only")
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Username already exists")
        return username

class admin_user_save(forms.ModelForm):
    fullname = forms.CharField(max_length=255, required=False,error_messages={
        "max_length": "Name is too long",
    })
    position = forms.CharField(max_length=255, required=False,error_messages={
        "max_length": "Position is too long",
    })
    office = forms.CharField(max_length=255, required=False,error_messages={
        "max_length": "Office is too long",
    })

    class Meta:
        model = Profile
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "fullname" : cleaned.get("fullname") or "Unknown",
            "position" : cleaned.get("position") or "Unknown",
            "office" : cleaned.get("office") or "Unknown",
        }

        self.mapped_data = mapped
        return cleaned
    
class admin_user_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, profile, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.profile = profile

    def clean_confirm(self):
        confirm = self.cleaned_data["confirm"].strip()
        expected = self.profile.fullname
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. User not deleted")
        return confirm

class admin_storage_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_confirm(self):
        confirm = self.cleaned_data["confirm"].strip()
        expected = "DELETE"
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. Storage not deleted")
        return confirm
