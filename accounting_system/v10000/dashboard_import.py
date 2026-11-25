from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET
from .unified_functions_aux import resolveEntity
from .utils.decorators import rate_limit

@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
def import_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    type = request.GET.get("type")
    rem = request.GET.get("rem")
    return render(request, "import_panel.html", {
        "import": type,
        "rem": rem
        })


@csrf_protect
@login_required
@require_GET
@rate_limit("ALL", "60/m")
def import_bank_view(request):
    entity, redirect_response = resolveEntity(request)
    if redirect_response:
        return redirect_response

    bank = request.GET.get("bank")
    return render(request, "import_bank_panel.html", {
        "bank": bank
        })
