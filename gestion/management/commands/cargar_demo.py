"""Deja la base con datos ficticios, siempre relativos a la fecha de hoy."""
from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from gestion import correos
from gestion.models import Cobro, CorreoEnviado, PlantillaCorreo, Propiedad, Usuario
from gestion.views import mes_actual, sumar_meses

CLAVE = "demo1234"

# Correos en example.com: dominio reservado, nunca llegan a una persona real.
PROPIETARIOS = [
    ("propietario", "Rodrigo", "Valenzuela"), ("patricia", "Patricia", "Morales"),
    ("hernan", "Hernán", "Castillo"), ("isabel", "Isabel", "Contreras"), ("marcelo", "Marcelo", "Araya"),
]
ARRENDATARIOS = [
    ("arrendatario", "Camila", "Rojas"), ("diego", "Diego", "Sepúlveda"), ("valentina", "Valentina", "Muñoz"),
    ("matias", "Matías", "Herrera"), ("javiera", "Javiera", "Pizarro"), ("felipe", "Felipe", "Navarrete"),
    ("antonia", "Antonia", "Guzmán"), ("sebastian", "Sebastián", "Lagos"), ("catalina", "Catalina", "Vera"),
    ("tomas", "Tomás", "Espinoza"), ("fernanda", "Fernanda", "Olivares"),
]
D, C = Propiedad.Tipo.DEPARTAMENTO, Propiedad.Tipo.CASA
# tipo, dirección, comuna, dorm, baños, m², canon, g. comunes, día venc., propietario, arrendatario,
# días para término de contrato, comportamiento
PROPIEDADES = [
    (D, "Av. Irarrázaval 2401, depto. 1204", "Ñuñoa", 2, 2, 62, 560000, 85000, 5, 0, 0, 210, "al_dia"),
    (D, "Av. Providencia 1650, depto. 803", "Providencia", 1, 1, 41, 490000, 72000, 5, 0, 1, 38, "al_dia"),
    (C, "Los Aromos 345", "La Reina", 4, 3, 168, 1350000, 0, 10, 1, 2, 300, "al_dia"),
    (D, "San Isidro 180, depto. 1507", "Santiago", 1, 1, 34, 340000, 58000, 5, 2, 3, 160, "moroso"),
    (D, "Av. Apoquindo 5230, depto. 601", "Las Condes", 3, 2, 96, 1120000, 165000, 10, 1, 4, 72, "al_dia"),
    (C, "Pasaje El Quillay 1120", "Maipú", 3, 2, 92, 620000, 0, 5, 3, 5, 250, "pendiente"),
    (D, "Av. Vicuña Mackenna 7255, depto. 910", "La Florida", 2, 1, 54, 430000, 66000, 15, 2, 6, 330, "pendiente"),
    (D, "Gran Avenida 4780, depto. 1102", "San Miguel", 2, 1, 50, 410000, 61000, 20, 4, 7, 120, "pendiente"),
    (C, "Los Copihues 88", "Peñalolén", 3, 2, 110, 780000, 0, 5, 3, 8, 190, "al_dia"),
    (D, "Av. Pedro de Valdivia 3120, depto. 405", "Ñuñoa", 2, 2, 68, 640000, 92000, 28, 4, 9, 18, "pendiente"),
    (D, "Merced 560, depto. 1210", "Santiago", 1, 1, 38, 370000, 60000, 10, 0, 10, 280, "al_dia"),
    (D, "Av. Ossa 1540, depto. 302", "La Reina", 2, 1, 58, 520000, 78000, 5, 1, None, None, ""),
    (C, "Camino La Viña 2215", "Puente Alto", 3, 1, 84, 480000, 0, 5, 4, None, None, ""),
]
PLANTILLAS = [
    ("Recordatorio de arriendo", "RECORDATORIO", "Tu arriendo de {{periodo}} vence el {{vencimiento}}",
     "Hola, {{arrendatario}}:\n\nTe recordamos que el arriendo de {{propiedad}} correspondiente a {{periodo}} "
     "vence el {{vencimiento}}.\n\nArriendo: {{arriendo}}\nGastos comunes: {{gastos_comunes}}\nTotal a pagar: {{monto_total}}\n\n"
     "Si ya hiciste el pago, no tienes que hacer nada más.\n\nSaludos,\n{{corredor}}\n{{telefono_corredor}}"),
    ("Aviso de atraso", "ATRASO", "Tu arriendo de {{periodo}} tiene {{dias_atraso}} días de atraso",
     "Hola, {{arrendatario}}:\n\nEl arriendo de {{propiedad}} de {{periodo}} venció el {{vencimiento}} y todavía "
     "no registramos tu pago. A la fecha lleva {{dias_atraso}} días de atraso.\n\nTotal pendiente: {{monto_total}}\n\n"
     "Si tuviste algún inconveniente, escríbeme o llámame al {{telefono_corredor}} y buscamos una solución.\n\nSaludos,\n{{corredor}}"),
    ("Pago recibido", "CONFIRMACION", "Recibimos tu pago de {{periodo}}",
     "Hola, {{arrendatario}}:\n\nConfirmamos la recepción de {{monto_total}} por el arriendo de {{propiedad}}, "
     "correspondiente a {{periodo}}.\n\n¡Gracias por pagar!\n\nSaludos,\n{{corredor}}"),
]


class Command(BaseCommand):
    help = "Borra los datos de la demo y los vuelve a crear."

    @transaction.atomic
    def handle(self, *args, **options):
        # Solo se borra la cuenta demo y su cartera; superusuarios y otras cuentas se conservan.
        Cobro.objects.filter(propiedad__corredor__username="corredor").delete()
        Propiedad.objects.filter(corredor__username="corredor").delete()
        Usuario.objects.filter(username="corredor").delete()

        corredor = Usuario.objects.create_user(
            "corredor", "andrea.fuentes@example.com", CLAVE, first_name="Andrea", last_name="Fuentes",
            rol=Usuario.Rol.CORREDOR, telefono="+56 9 5555 0101",
        )
        propietarios = [self.persona(corredor, "PROPIETARIO", i, *p) for i, p in enumerate(PROPIETARIOS)]
        arrendatarios = [self.persona(corredor, "ARRENDATARIO", i + 10, *p) for i, p in enumerate(ARRENDATARIOS)]
        for nombre, tipo, asunto, cuerpo in PLANTILLAS:
            PlantillaCorreo.objects.create(corredor=corredor, nombre=nombre, tipo=tipo, asunto=asunto, cuerpo=cuerpo)

        hoy, periodo = timezone.localdate(), mes_actual()
        for i, (tipo, direccion, comuna, dorm, banos, m2, canon, gc, dia, dueno, arr, termino, conducta) in enumerate(PROPIEDADES):
            fin = hoy + timedelta(days=termino) if termino else None
            prop = Propiedad.objects.create(
                corredor=corredor, propietario=propietarios[dueno],
                arrendatario=arrendatarios[arr] if arr is not None else None, tipo=tipo, direccion=direccion,
                comuna=comuna, dormitorios=dorm, banos=banos, superficie=m2, canon=canon, gastos_comunes=gc,
                dia_vencimiento=dia, comision_pct=[7, 8, 7.5][i % 3], fin_contrato=fin,
                inicio_contrato=fin - timedelta(days=365 * 2) if fin else None,
            )
            if not prop.arrendada:
                continue
            # Algunos contratos parten después: la recaudación crece mes a mes.
            meses = 6 if i < 7 else 13 - i
            for n in range(meses - 1, -1, -1):
                cobro = Cobro.para(prop, sumar_meses(periodo, -n))
                impago = (n == 0 and conducta in ("pendiente", "moroso")) or (n == 1 and conducta == "moroso")
                if not impago:
                    pago = cobro.vencimiento - timedelta(days=(i + n) % 4)
                    cobro.fecha_pago = min(pago, hoy)
                cobro.save()
                if n == 1 or (n == 0 and not impago):
                    self.historial(cobro, hoy)

        self.stdout.write(self.style.SUCCESS(
            f"Demo lista. Usuarios: corredor, propietario, arrendatario (clave: {CLAVE})"
        ))

    def persona(self, corredor, rol, i, usuario, nombre, apellido):
        # RUT con formato de ejemplo, sin correspondencia con personas.
        persona = Usuario(
            username=usuario, first_name=nombre, last_name=apellido, rol=rol, corredor=corredor,
            email=f"{usuario}@example.com", telefono=f"+56 9 5555 {1000 + i * 37}", rut=f"99.{100 + i}.{200 + i * 13}-K",
        )
        # Solo las cuentas que se muestran en el login tienen acceso.
        if usuario in ("propietario", "arrendatario"):
            persona.set_password(CLAVE)
        else:
            persona.set_unusable_password()
        persona.save()
        return persona

    def historial(self, cobro, hoy):
        """Registra correos pasados sin enviarlos."""
        tipo = "CONFIRMACION" if cobro.fecha_pago else "ATRASO"
        plantilla = cobro.propiedad.corredor.plantillas.get(tipo=tipo)
        fecha = cobro.fecha_pago or min(cobro.vencimiento + timedelta(days=3), hoy)
        asunto, cuerpo = correos.redactar(plantilla, cobro)
        if tipo == "ATRASO":
            valores = {**correos.valores_de(cobro), "dias_atraso": max((fecha - cobro.vencimiento).days, 1)}
            asunto, cuerpo = correos.reemplazar(plantilla.asunto, valores), correos.reemplazar(plantilla.cuerpo, valores)
        CorreoEnviado.objects.create(
            cobro=cobro, plantilla=plantilla, destinatario=cobro.arrendatario.email, asunto=asunto, cuerpo=cuerpo,
            # Horario de oficina, pero nunca en el futuro.
            enviado=min(
                timezone.make_aware(datetime.combine(fecha, time(9 + cobro.pk % 9, cobro.pk * 7 % 60))), timezone.now()
            ),
        )
