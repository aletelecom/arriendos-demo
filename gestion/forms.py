import uuid

from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .correos import variables_desconocidas
from .models import PlantillaCorreo, Propiedad, Usuario


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "El usuario o la contraseña no coinciden. Revísalos e intenta de nuevo.",
        "inactive": "Esta cuenta está desactivada.",
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        # Propietarios y arrendatarios son contactos de la cartera, no usuarios del sistema.
        if user.rol != Usuario.Rol.CORREDOR:
            raise self.get_invalid_login_error()


class PropiedadForm(forms.ModelForm):
    class Meta:
        model = Propiedad
        exclude = ["corredor"]
        widgets = {
            "inicio_contrato": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "fin_contrato": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notas": forms.Textarea(attrs={"rows": 3}),
            "direccion": forms.TextInput(attrs={"placeholder": "Av. Irarrázaval 2401, depto. 1204"}),
            "comuna": forms.TextInput(attrs={"placeholder": "Ñuñoa"}),
        }

    def __init__(self, *args, corredor, **kwargs):
        super().__init__(*args, **kwargs)
        contactos = corredor.contactos.all()
        self.fields["propietario"].queryset = contactos.filter(rol=Usuario.Rol.PROPIETARIO)
        self.fields["propietario"].empty_label = "Elige un propietario"
        self.fields["arrendatario"].queryset = contactos.filter(rol=Usuario.Rol.ARRENDATARIO)
        self.fields["arrendatario"].empty_label = "Sin arrendatario (disponible)"

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("inicio_contrato"), datos.get("fin_contrato")
        if inicio and fin and fin <= inicio:
            self.add_error("fin_contrato", "El término debe ser posterior al inicio del contrato.")
        return datos


class PersonaForm(forms.ModelForm):
    rol = forms.ChoiceField(
        label="Tipo de persona", choices=[c for c in Usuario.Rol.choices if c[0] != "CORREDOR"]
    )

    class Meta:
        model = Usuario
        fields = ["rol", "first_name", "last_name", "rut", "email", "telefono"]
        labels = {"first_name": "Nombre", "last_name": "Apellido", "email": "Correo electrónico"}
        widgets = {
            "rut": forms.TextInput(attrs={"placeholder": "12.345.678-9"}),
            "telefono": forms.TextInput(attrs={"placeholder": "+56 9 1234 5678"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in ("first_name", "last_name", "email"):
            self.fields[campo].required = True
        if self.instance.pk:
            # Cambiar el perfil dejaría propiedades asociadas a un rol equivocado.
            del self.fields["rol"]

    def save(self, commit=True):
        persona = super().save(commit=False)
        if not persona.pk:
            # Sin registro de usuarios en la demo: queda como contacto, sin acceso.
            persona.username = f"contacto-{uuid.uuid4().hex[:12]}"
            persona.set_unusable_password()
        if commit:
            persona.save()
        return persona


class PlantillaForm(forms.ModelForm):
    class Meta:
        model = PlantillaCorreo
        fields = ["nombre", "tipo", "asunto", "cuerpo"]
        widgets = {"cuerpo": forms.Textarea(attrs={"rows": 13})}

    def _validar(self, campo):
        texto = self.cleaned_data[campo]
        if malas := variables_desconocidas(texto):
            lista = ", ".join("{{%s}}" % v for v in malas)
            raise forms.ValidationError(f"No reconocemos: {lista}. Usa las variables de la lista.")
        return texto

    def clean_asunto(self):
        return self._validar("asunto")

    def clean_cuerpo(self):
        return self._validar("cuerpo")
