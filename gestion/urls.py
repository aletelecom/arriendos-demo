from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.landing, name="landing"),
    path("ingresar/", views.Ingresar.as_view(), name="login"),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("inicio/", views.inicio, name="inicio"),
    # Corredor
    path("panel/", views.panel, name="panel"),
    path("propiedades/", views.propiedades, name="propiedades"),
    path("propiedades/nueva/", views.propiedad_form, name="propiedad_nueva"),
    path("propiedades/<int:pk>/", views.propiedad, name="propiedad"),
    path("propiedades/<int:pk>/editar/", views.propiedad_form, name="propiedad_editar"),
    path("propiedades/<int:pk>/eliminar/", views.propiedad_eliminar, name="propiedad_eliminar"),
    path("cobros/", views.cobros, name="cobros"),
    path("cobros/generar/", views.cobros_generar, name="cobros_generar"),
    path("cobros/avisar/", views.cobros_avisar, name="cobros_avisar"),
    path("cobros/<int:pk>/pago/", views.cobro_pago, name="cobro_pago"),
    path("cobros/<int:pk>/avisar/", views.cobro_avisar, name="cobro_avisar"),
    path("personas/", views.personas, name="personas"),
    path("personas/nueva/", views.persona_form, name="persona_nueva"),
    path("personas/<int:pk>/editar/", views.persona_form, name="persona_editar"),
    path("correos/", views.correos_vista, name="correos"),
    path("correos/nueva/", views.plantilla_form, name="plantilla_nueva"),
    path("correos/<int:pk>/", views.plantilla_form, name="plantilla_editar"),
    path("correos/<int:pk>/eliminar/", views.plantilla_eliminar, name="plantilla_eliminar"),
    # Portales de consulta
    path("propietario/", views.portal_propietario, name="portal_propietario"),
    path("arrendatario/", views.portal_arrendatario, name="portal_arrendatario"),
]
