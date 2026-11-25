from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.db.models.expressions import RawSQL
from django.db import connection

User = get_user_model()

class CaseSensitiveModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None

        qs = User.objects.all()

        if connection.vendor == "mysql":
            qs = qs.extra(where=["BINARY username = %s"], params=[username])
        else:
            qs = qs.filter(username=username)

        try:
            user = qs.get()
        except User.DoesNotExist:
            return None

        if user.check_password(password):
            return user
        return None