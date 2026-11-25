from django.contrib.auth.models import User
from django.contrib.auth.signals import user_logged_in,user_logged_out
from django.contrib.sessions.models import Session
from django.db.models.signals import post_save, post_migrate
from django.shortcuts import redirect
from django.dispatch import receiver
from django.utils import timezone
from datetime import timedelta
from .models import Entity, Profile, Settings, DEFAULT_ENTITY_SETTINGS

LOCKOUT_SECONDS = 60

CLIENT_HEADER = "X-Client-App"
CLIENT_HEADER_VALUE = "AccountingDesktop"

@receiver(user_logged_in)
def enforce_single_session(sender, request, user, **kwargs):
    remote_addr = request.META.get("REMOTE_ADDR")
    if remote_addr in ("127.0.0.1", "::1"):
        return
    sessions = Session.objects.filter(expire_date__gte=timezone.now())
    for session in sessions:
        data = session.get_decoded()
        if data.get("_auth_user_id") == str(user.id) and session.session_key != request.session.session_key:           
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.locked = timezone.now() + timedelta(seconds=LOCKOUT_SECONDS)
            profile.save(update_fields=["locked"])
            return redirect("logout")

@receiver(user_logged_out)
def clear_lockout(sender, request, user, **kwargs):
    if user is None:
        return
    try:
        profile = user.profile
        profile.locked = None
        profile.save(update_fields=["locked"])
    except Profile.DoesNotExist:
        pass

@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
    instance.profile.save()

@receiver(post_migrate)
def seed_settings(sender, **kwargs):
    for entity in Entity.objects.all():
        default_ids = {d["settings_id"] for d in DEFAULT_ENTITY_SETTINGS}
        for default in DEFAULT_ENTITY_SETTINGS:

            obj, created = Settings.objects.get_or_create(
                entity=entity,
                settings_id=default["settings_id"],
                defaults=default
            )

            if not created:
                updated = False

                for field in [
                    "settings_name",
                    "settings_selection",
                    "settings_type",
                    "settings_explanation",
                ]:
                    new_val = default.get(field, "")
                    if getattr(obj, field) != new_val:
                        setattr(obj, field, new_val)
                        updated = True

                if updated:
                    obj.save()
        Settings.objects.filter(entity=entity).exclude(settings_id__in=default_ids).delete()