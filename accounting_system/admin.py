from django.contrib import admin
from .models import Profile, Entity

# Register your models here.

admin.site.register(Profile)

@admin.register(Entity)
class EntityAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")