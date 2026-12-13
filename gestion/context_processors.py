from django.conf import settings


def marca(request):
    return {
        "MARCA": settings.MARCA,
        "MODO_DEMO": settings.MODO_DEMO,
        "CORREO_REAL": settings.CORREO_REAL,
        "CONTACTO_EMAIL": settings.CONTACTO_EMAIL,
        "CONTACTO_WHATSAPP": settings.CONTACTO_WHATSAPP,
    }
