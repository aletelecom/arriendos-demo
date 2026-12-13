from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .correos import redactar, variables_desconocidas
from .models import Cobro, PlantillaCorreo, Propiedad, Usuario
from .views import mes_actual, sumar_meses


class DemoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", verbosity=0, stdout=StringIO())
        cls.corredor = Usuario.objects.get(username="corredor")
        cls.otro = Usuario.objects.create_user("otro", password="x", rol="CORREDOR")

    def setUp(self):
        self.client.force_login(self.corredor)

    def test_login_lleva_a_cada_perfil_a_su_vista(self):
        self.client.logout()
        for usuario, destino in [("corredor", "panel"), ("propietario", "portal_propietario"),
                                 ("arrendatario", "portal_arrendatario")]:
            r = self.client.post(reverse("login"), {"username": usuario, "password": "demo1234"}, follow=True)
            self.assertEqual(r.redirect_chain[-1][0], reverse(destino))
            self.assertEqual(r.status_code, 200)
            self.client.post(reverse("logout"))

    def test_paginas_cargan(self):
        p = Propiedad.objects.first()
        for ruta in ["landing", "panel", "propiedades", "propiedad_nueva", "cobros", "personas", "persona_nueva",
                     "correos", "plantilla_nueva"]:
            self.assertEqual(self.client.get(reverse(ruta)).status_code, 200, ruta)
        for ruta, pk in [("propiedad", p.pk), ("propiedad_editar", p.pk), ("propiedad_eliminar", p.pk),
                         ("cobro_avisar", p.cobros.first().pk), ("persona_editar", p.propietario_id),
                         ("plantilla_editar", self.corredor.plantillas.first().pk)]:
            self.assertEqual(self.client.get(reverse(ruta, args=[pk])).status_code, 200, ruta)
        self.assertEqual(self.client.get(reverse("cobros") + "?mes=xx").status_code, 200)

    def test_otro_perfil_no_entra_al_panel(self):
        self.client.force_login(Usuario.objects.get(username="arrendatario"))
        self.assertRedirects(self.client.get(reverse("panel")), reverse("inicio"), fetch_redirect_response=False)

    def test_un_corredor_no_ve_la_cartera_de_otro(self):
        p, cobro = Propiedad.objects.first(), Cobro.objects.first()
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(reverse("propiedad", args=[p.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("cobro_pago", args=[cobro.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("panel")).status_code, 200)  # cartera vacía

    def test_crear_propiedad_asociar_y_generar_cobro(self):
        dueno = self.corredor.contactos.filter(rol="PROPIETARIO").first()
        arr = self.corredor.contactos.filter(rol="ARRENDATARIO").first()
        datos = {"tipo": "CASA", "direccion": "Los Robles 10", "comuna": "Ñuñoa", "dormitorios": 3, "banos": 2,
                 "superficie": 100, "canon": 700000, "gastos_comunes": 0, "comision_pct": "7", "dia_vencimiento": 5,
                 "propietario": dueno.pk, "arrendatario": arr.pk}
        self.client.post(reverse("propiedad_nueva"), datos)
        p = Propiedad.objects.get(direccion="Los Robles 10")
        self.assertEqual((p.corredor, p.propietario, p.arrendatario), (self.corredor, dueno, arr))
        for _ in range(2):  # generar dos veces no duplica
            self.client.post(reverse("cobros_generar"), {"mes": f"{mes_actual():%Y-%m}"})
        self.assertEqual(p.cobros.get().comision, 49000)

    def test_registrar_y_deshacer_pago(self):
        c = Cobro.objects.impagos().first()
        url = reverse("cobro_pago", args=[c.pk])
        self.client.post(url)
        c.refresh_from_db()
        self.assertEqual(c.estado, "pagado")
        self.client.post(url)
        c.refresh_from_db()
        self.assertIsNone(c.fecha_pago)

    def test_aviso_usa_la_plantilla_editada(self):
        c = Cobro.objects.filter(periodo=mes_actual()).impagos().first()
        c.vencimiento = timezone.localdate() - timedelta(days=4)
        c.save()
        t = self.corredor.plantillas.get(tipo="ATRASO")
        self.client.post(reverse("plantilla_editar", args=[t.pk]), {
            "nombre": t.nombre, "tipo": t.tipo, "asunto": "Atraso de {{ dias_atraso }} días",
            "cuerpo": "Hola {{arrendatario}}, debes {{monto_total}}"})
        self.client.post(reverse("cobro_avisar", args=[c.pk]))
        self.assertEqual(mail.outbox[0].subject, "Atraso de 4 días")
        self.assertIn(c.arrendatario.first_name, mail.outbox[0].body)
        self.assertTrue(c.correos.filter(asunto="Atraso de 4 días").exists())

    def test_aviso_masivo_solo_a_impagos(self):
        impagos = Cobro.objects.filter(periodo=mes_actual()).impagos().count()
        self.client.post(reverse("cobros_avisar"), {"mes": f"{mes_actual():%Y-%m}"})
        self.assertEqual(len(mail.outbox), impagos)

    def test_variables(self):
        self.assertEqual(variables_desconocidas("{{arrendatario}} {{inventada}}"), ["inventada"])
        for t in PlantillaCorreo.objects.all():
            self.assertNotIn("{{", "".join(redactar(t, Cobro.objects.first())))

    def test_sumar_meses(self):
        enero = mes_actual().replace(month=1)
        self.assertEqual(sumar_meses(enero, -1), enero.replace(year=enero.year - 1, month=12))
