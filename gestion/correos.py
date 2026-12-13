"""Plantillas de correo: variables disponibles, reemplazo y envío."""
import re

from django.core.mail import EmailMessage
from django.utils import timezone
from django.utils.formats import date_format

from .models import CorreoEnviado, PlantillaCorreo
from .templatetags.formato import clp

PATRON = re.compile(r"\{\{\s*(\w+)\s*\}\}")

# nombre → (descripción, valor de ejemplo)
VARIABLES = {
    "arrendatario": ("Nombre del arrendatario", "Camila"),
    "propiedad": ("Dirección de la propiedad", "Av. Irarrázaval 2401, depto. 1204, Ñuñoa"),
    "periodo": ("Mes que se cobra", "marzo de 2027"),
    "monto_total": ("Total a pagar", "$645.000"),
    "arriendo": ("Valor del arriendo", "$560.000"),
    "gastos_comunes": ("Gastos comunes", "$85.000"),
    "vencimiento": ("Fecha de vencimiento", "5 de marzo"),
    "dias_atraso": ("Días de atraso", "4"),
    "corredor": ("Tu nombre", "Andrea Fuentes"),
    "telefono_corredor": ("Tu teléfono", "+56 9 5555 0101"),
}

TIPO_POR_ESTADO = {
    "pendiente": PlantillaCorreo.Tipo.RECORDATORIO,
    "atrasado": PlantillaCorreo.Tipo.ATRASO,
    "pagado": PlantillaCorreo.Tipo.CONFIRMACION,
}


def variables_desconocidas(texto):
    return sorted({v for v in PATRON.findall(texto) if v not in VARIABLES})


def reemplazar(texto, valores):
    return PATRON.sub(lambda m: str(valores.get(m[1], m[0])), texto)


def valores_de(cobro):
    corredor = cobro.propiedad.corredor
    return {
        "arrendatario": cobro.arrendatario.first_name or str(cobro.arrendatario),
        "propiedad": str(cobro.propiedad),
        "periodo": date_format(cobro.periodo, r"F \d\e Y").lower(),
        "monto_total": clp(cobro.total),
        "arriendo": clp(cobro.canon),
        "gastos_comunes": clp(cobro.gastos_comunes),
        "vencimiento": date_format(cobro.vencimiento, r"j \d\e F").lower(),
        "dias_atraso": cobro.dias_atraso,
        "corredor": str(corredor),
        "telefono_corredor": corredor.telefono,
    }


def redactar(plantilla, cobro):
    """Devuelve (asunto, cuerpo) con los datos del cobro."""
    valores = valores_de(cobro)
    asunto = " ".join(reemplazar(plantilla.asunto, valores).split())
    return asunto, reemplazar(plantilla.cuerpo, valores)


def plantilla_sugerida(cobro):
    plantillas = cobro.propiedad.corredor.plantillas.all()
    return plantillas.filter(tipo=TIPO_POR_ESTADO[cobro.estado]).first()


def enviar(plantilla, cobro):
    asunto, cuerpo = redactar(plantilla, cobro)
    corredor = cobro.propiedad.corredor
    EmailMessage(
        asunto, cuerpo, to=[cobro.arrendatario.email],
        reply_to=[corredor.email] if corredor.email else None,
    ).send()
    return CorreoEnviado.objects.create(
        cobro=cobro, plantilla=plantilla, destinatario=cobro.arrendatario.email,
        asunto=asunto, cuerpo=cuerpo, enviado=timezone.now(),
    )
