import json

from django.http import JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from home.chat_visitantes import responder
from home.models import CITY_CHOICES, Consulta


@require_POST
def enviar_consulta(request):
    ciudades = {value for value, _label in CITY_CHOICES}
    ciudad = request.POST.get("ciudad", "")
    if ciudad not in ciudades:
        ciudad = "Ushuaia"
    Consulta.objects.create(
        nombre=request.POST.get("nombre", "").strip()[:160],
        ciudad=ciudad,
        email=request.POST.get("email", "").strip()[:254],
        institucion=request.POST.get("institucion", "").strip()[:180],
        mensaje=request.POST.get("mensaje", "").strip(),
    )
    return redirect("/?enviado=1#contacto")


@require_POST
def guia_visitantes(request):
    if request.content_type and "application/json" in request.content_type:
        try:
            datos = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            datos = {}
    else:
        datos = request.POST
    mensaje = (datos.get("mensaje") or "")[:500]
    contexto = datos.get("contexto") or "publico"
    return JsonResponse(responder(request, mensaje, contexto))
