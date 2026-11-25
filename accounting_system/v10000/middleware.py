from ..models import Entity
from .unified_functions_aux import fetchObject

class EntityContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = request.session.get("entity_token")
        request.entity = fetchObject(token,Entity.objects)
        return self.get_response(request)