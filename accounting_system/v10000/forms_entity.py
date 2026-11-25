from django import forms
from django.contrib.auth import authenticate
from ..models import Entity

class form_entity_add(forms.Form):
    name = forms.CharField(max_length=255, required=True,error_messages={
        "max_length": "Name is too long",
        "required": "Name is required",
    })

    class Meta:
        model = Entity
        fields = []

    def clean(self):
        cleaned = super().clean()

        mapped = {
            "name" : cleaned.get("name"),
        }
        
        self.mapped_data = mapped
        return cleaned

class form_entity_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long",
        })
    password = forms.CharField(widget=forms.PasswordInput, required=True)

    def __init__(self, user, entity, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.entity = entity

    def clean_confirm(self): 
        name = self.cleaned_data["confirm"] 
        if name != self.entity.name: 
            raise forms.ValidationError("Name mismatch") 
        return name
    
    def clean_password(self):
        password = self.cleaned_data['password']
        if not authenticate(username=self.user.username, password=password):
            raise forms.ValidationError("Invalid password")
        return password