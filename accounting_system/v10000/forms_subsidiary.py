from django import forms
from decimal import Decimal,ROUND_HALF_UP
from ..models import Others_fields

class item_add(forms.ModelForm):
    date = forms.DateField(required=False, error_messages={
        "required": "Date is required",
    })
    number = forms.CharField(max_length=255, required=False, error_messages={
        "required": "Number is required",
        "max_length": "Number is too long",
    })
    code = forms.CharField(max_length=255, required=True, error_messages={
        "required": "ID is required",
        "max_length": "ID is too long",
    })
    name = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Name is too long",
    })
    accountable = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Accountable name is too long",
    })
    counts = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Count is too long",
    })
    info_address = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Address is too long",
    })
    info_contact = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Contact is too long",
    })
    info_office = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Office Name is too long",
    })
    info_business = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Business Name is too long",
    })
    info_tin = forms.CharField(max_length=20, required=False, error_messages={
        "max_length": "Tax Identification Number is too long",
    })
    remarks = forms.CharField(required=False, widget=forms.Textarea)
    description = forms.CharField(required=False, widget=forms.Textarea)
    property_land_lot = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Land lot is too long",
    })
    property_land_title = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Land title is too long",
    })
    property_land_area = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Land area is too long",
    })
    property_land_classification = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Land classification is too long",
    })
    property_land_td = forms.CharField(required=False, widget=forms.Textarea)
    property_bldg_made = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Building made is too long",
    })
    property_bldg_floor = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Building floor is too long",
    })
    property_bldg_area = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Building area is too long",
    })
    property_road_made = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Road made is too long",
    })
    property_road_length = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Road length is too long",
    })
    property_road_width = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Road width is too long",
    })
    property_road_thickness = forms.CharField(max_length=255, required=False, error_messages={
        "max_length": "Road thickness is too long",
    })
    method = forms.CharField(max_length=20, required=False, error_messages={
        "max_length": "Method is too long",
    })
    frequency = forms.CharField(max_length=20, required=False, error_messages={
        "max_length": "Frequency is too long",
    })
    date_started = forms.DateField(required=False)
    life = forms.CharField(max_length=10, required=False, error_messages={
        "max_length": "Life is too long",
    })
    rate = forms.CharField(max_length=20, required=False, error_messages={
        "max_length": "Rate is too long",
    })
    monthly = forms.CharField(max_length=20, required=False, error_messages={
        "max_length": "Monthly is too long",
    })
    salvage = forms.CharField(max_length=20, required=False, error_messages={
        "max_length": "Salvage is too long",
    })

    class Meta:
        model = Others_fields
        fields = [
            "date",
            "code",
            "name",
            "accountable",
            "counts",
            "location",
            "remarks",
            "description",
            "info_address",
            "info_contact",
            "info_office",
            "info_business",
            "info_tin",
            "property_land_lot",
            "property_land_title",
            "property_land_area",
            "property_land_classification",
            "property_land_td",
            "property_bldg_made",
            "property_bldg_floor",
            "property_bldg_area",
            "property_road_made",
            "property_road_length",
            "property_road_width",
            "property_road_thickness",
            "method",
            "frequency",
            "date_started",
            "life",
            "rate",
            "monthly",
            "salvage",
        ]
        
    def clean_rate(self):
        val = self.cleaned_data.get("rate")
        if val:
            try:
                return Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            except Exception:
                raise forms.ValidationError("Invalid format")
        return None
    
    def clean_monthly(self):
        val = self.cleaned_data.get("monthly")
        if val:
            try:
                return Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            except Exception:
                raise forms.ValidationError("Invalid format")
        return None
    
    def clean_salvage(self):
        val = self.cleaned_data.get("salvage")
        if val:
            try:
                return Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            except Exception:
                raise forms.ValidationError("Invalid format")
        return None
    
class item_remove(forms.Form):
    confirm = forms.CharField(max_length=255, required=True, error_messages={
        "required": "Confirmation is required",
        "max_length": "Confirmation is too long"
    })

    def __init__(self, item, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.item = item

    def clean_confirm(self):
        confirm = self.cleaned_data["confirm"].strip()
        expected = self.item.name
        if confirm != expected:
            raise forms.ValidationError("Confirmation mismatch. Item not deleted")
        return confirm