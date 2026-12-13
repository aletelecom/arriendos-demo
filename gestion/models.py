from datetime import date

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Usuario(AbstractUser):
    class Rol(models.TextChoices):
        CORREDOR = "CORREDOR", "Corredor de propiedades"
        PROPIETARIO = "PROPIETARIO", "Propietario"
        ARRENDATARIO = "ARRENDATARIO", "Arrendatario"

    rol = models.CharField(max_length=15, choices=Rol.choices, default=Rol.CORREDOR)
    rut = models.CharField("RUT", max_length=12, blank=True)
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    # Propietarios y arrendatarios pertenecen a la cartera de un corredor.
    corredor = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="contactos",
        limit_choices_to={"rol": "CORREDOR"},
    )

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def iniciales(self):
        return (self.first_name[:1] + self.last_name[:1]).upper() or self.username[:2].upper()


class Propiedad(models.Model):
    class Tipo(models.TextChoices):
        DEPARTAMENTO = "DEPARTAMENTO", "Departamento"
        CASA = "CASA", "Casa"

    corredor = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="propiedades_a_cargo")
    propietario = models.ForeignKey(
        Usuario, on_delete=models.PROTECT, related_name="propiedades", verbose_name="propietario"
    )
    arrendatario = models.ForeignKey(
        Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="arriendos",
        verbose_name="arrendatario",
    )
    tipo = models.CharField(max_length=15, choices=Tipo.choices, default=Tipo.DEPARTAMENTO)
    direccion = models.CharField("dirección", max_length=160)
    comuna = models.CharField(max_length=60)
    dormitorios = models.PositiveSmallIntegerField(default=2, validators=[MaxValueValidator(20)])
    banos = models.PositiveSmallIntegerField("baños", default=1, validators=[MaxValueValidator(20)])
    superficie = models.PositiveIntegerField("superficie (m²)", default=60, validators=[MinValueValidator(1)])
    canon = models.PositiveIntegerField("arriendo mensual ($)", validators=[MinValueValidator(1)])
    gastos_comunes = models.PositiveIntegerField("gastos comunes ($)", default=0)
    comision_pct = models.DecimalField(
        "comisión de administración (%)", max_digits=4, decimal_places=1, default=7,
        validators=[MinValueValidator(0), MaxValueValidator(50)],
    )
    dia_vencimiento = models.PositiveSmallIntegerField(
        "día de vencimiento", default=5, validators=[MinValueValidator(1), MaxValueValidator(28)]
    )
    inicio_contrato = models.DateField("inicio de contrato", null=True, blank=True)
    fin_contrato = models.DateField("término de contrato", null=True, blank=True)
    notas = models.TextField("notas internas", blank=True)

    class Meta:
        verbose_name = "propiedad"
        verbose_name_plural = "propiedades"
        ordering = ["pk"]

    def __str__(self):
        return f"{self.direccion}, {self.comuna}"

    @property
    def codigo(self):
        return f"{self.tipo[0]}-{100 + self.pk}" if self.pk else ""

    @property
    def arrendada(self):
        return self.arrendatario_id is not None

    @property
    def dias_para_termino(self):
        return (self.fin_contrato - timezone.localdate()).days if self.fin_contrato else None


class CobroQuerySet(models.QuerySet):
    def pagados(self):
        return self.filter(fecha_pago__isnull=False)

    def impagos(self):
        return self.filter(fecha_pago__isnull=True)

    def atrasados(self):
        return self.impagos().filter(vencimiento__lt=timezone.localdate())

    def pendientes(self):
        return self.impagos().filter(vencimiento__gte=timezone.localdate())


class Cobro(models.Model):
    """Cobro mensual. Guarda una copia de los montos para no alterar el historial si cambia el canon."""

    propiedad = models.ForeignKey(Propiedad, on_delete=models.CASCADE, related_name="cobros")
    arrendatario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="cobros")
    periodo = models.DateField(help_text="Primer día del mes cobrado")
    canon = models.PositiveIntegerField()
    gastos_comunes = models.PositiveIntegerField(default=0)
    comision = models.PositiveIntegerField("comisión", default=0)
    vencimiento = models.DateField()
    fecha_pago = models.DateField(null=True, blank=True)

    objects = CobroQuerySet.as_manager()

    class Meta:
        ordering = ["-periodo", "vencimiento", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["propiedad", "periodo"], name="un_cobro_por_propiedad_y_mes")
        ]

    def __str__(self):
        return f"{self.propiedad} · {self.periodo:%m/%Y}"

    @classmethod
    def para(cls, propiedad, periodo: date):
        """Arma (sin guardar) el cobro de una propiedad para un mes."""
        return cls(
            propiedad=propiedad,
            arrendatario=propiedad.arrendatario,
            periodo=periodo,
            canon=propiedad.canon,
            gastos_comunes=propiedad.gastos_comunes,
            comision=round(propiedad.canon * propiedad.comision_pct / 100),
            vencimiento=periodo.replace(day=propiedad.dia_vencimiento),
        )

    @property
    def total(self):
        return self.canon + self.gastos_comunes

    @property
    def liquidacion(self):
        """Lo que recibe el propietario: canon menos comisión."""
        return self.canon - self.comision

    @property
    def dias_atraso(self):
        if self.fecha_pago:
            return 0
        return max((timezone.localdate() - self.vencimiento).days, 0)

    @property
    def estado(self):
        if self.fecha_pago:
            return "pagado"
        return "atrasado" if self.dias_atraso else "pendiente"


class PlantillaCorreo(models.Model):
    class Tipo(models.TextChoices):
        RECORDATORIO = "RECORDATORIO", "Recordatorio de pago"
        ATRASO = "ATRASO", "Aviso de atraso"
        CONFIRMACION = "CONFIRMACION", "Confirmación de pago"
        OTRO = "OTRO", "Otro"

    corredor = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="plantillas")
    nombre = models.CharField(max_length=80)
    tipo = models.CharField("se usa para", max_length=15, choices=Tipo.choices, default=Tipo.RECORDATORIO)
    asunto = models.CharField(max_length=160)
    cuerpo = models.TextField("mensaje")
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "plantilla de correo"
        verbose_name_plural = "plantillas de correo"
        ordering = ["pk"]

    def __str__(self):
        return self.nombre


class CorreoEnviado(models.Model):
    cobro = models.ForeignKey(Cobro, on_delete=models.CASCADE, related_name="correos")
    plantilla = models.ForeignKey(PlantillaCorreo, null=True, on_delete=models.SET_NULL)
    destinatario = models.EmailField()
    asunto = models.CharField(max_length=300)
    cuerpo = models.TextField()
    enviado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "correo enviado"
        verbose_name_plural = "correos enviados"
        ordering = ["-enviado", "-pk"]

    def __str__(self):
        return f"{self.asunto} → {self.destinatario}"
