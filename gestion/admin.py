from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Cobro, CorreoEnviado, PlantillaCorreo, Propiedad, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ["username", "first_name", "last_name", "rol", "corredor"]
    list_filter = ["rol"]
    fieldsets = UserAdmin.fieldsets + (("Perfil", {"fields": ["rol", "rut", "telefono", "corredor"]}),)


@admin.register(Propiedad)
class PropiedadAdmin(admin.ModelAdmin):
    list_display = ["codigo", "direccion", "comuna", "propietario", "arrendatario", "canon"]
    list_filter = ["tipo", "comuna"]


@admin.register(Cobro)
class CobroAdmin(admin.ModelAdmin):
    list_display = ["propiedad", "periodo", "arrendatario", "total", "vencimiento", "estado"]
    list_filter = ["periodo"]


admin.site.register(PlantillaCorreo)
admin.site.register(CorreoEnviado)
