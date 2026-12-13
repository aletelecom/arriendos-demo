from datetime import date, timedelta
from functools import wraps
from smtplib import SMTPException

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import correos
from .forms import LoginForm, PersonaForm, PlantillaForm, PropiedadForm
from .models import Cobro, CorreoEnviado, PlantillaCorreo, Propiedad, Usuario
from .planes import PLANES

Rol = Usuario.Rol
INICIO_POR_ROL = {
    Rol.CORREDOR: "panel",
    Rol.PROPIETARIO: "portal_propietario",
    Rol.ARRENDATARIO: "portal_arrendatario",
}


# --- Utilidades --------------------------------------------------------------

def solo_rol(rol):
    """Exige sesión iniciada y el perfil indicado; si no, lleva al inicio que corresponde."""
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(request, *args, **kwargs):
            if request.user.rol != rol:
                return redirect("inicio")
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador


solo_corredor = solo_rol(Rol.CORREDOR)


def sumar_meses(periodo, n):
    indice = periodo.year * 12 + periodo.month - 1 + n
    return date(indice // 12, indice % 12 + 1, 1)


def mes_actual():
    return timezone.localdate().replace(day=1)


def leer_periodo(texto):
    """'2026-12' → date(2026, 12, 1). Ante cualquier valor inválido, el mes actual."""
    try:
        anio, mes = texto.split("-")
        periodo = date(int(anio), int(mes), 1)
    except (AttributeError, ValueError):
        return mes_actual()
    return periodo if 2000 <= periodo.year <= 2100 else mes_actual()


def volver(request, defecto):
    destino = request.POST.get("volver", "")
    if url_has_allowed_host_and_scheme(destino, {request.get_host()}, request.is_secure()):
        return redirect(destino)
    return redirect(defecto)


def cobros_de(corredor):
    return Cobro.objects.filter(propiedad__corredor=corredor).select_related(
        "propiedad__corredor", "arrendatario"
    )


def suma_total(queryset):
    return queryset.aggregate(t=Sum(F("canon") + F("gastos_comunes")))["t"] or 0


def sin_cobro(corredor, periodo):
    return (
        corredor.propiedades_a_cargo.filter(arrendatario__isnull=False)
        .exclude(cobros__periodo=periodo)
        .select_related("arrendatario")
    )


def resumen_mes(corredor, periodo):
    """Montos y cantidades del mes por estado, con su proporción para la barra."""
    base = Cobro.objects.filter(propiedad__corredor=corredor, periodo=periodo)
    total = suma_total(base)
    partes = []
    for clave, nombre, qs in [
        ("pagado", "Pagado", base.pagados()),
        ("pendiente", "Por vencer", base.pendientes()),
        ("atrasado", "Atrasado", base.atrasados()),
    ]:
        monto = suma_total(qs)
        partes.append({
            "clave": clave, "nombre": nombre, "monto": monto, "cantidad": qs.count(),
            "pct": round(monto * 100 / total) if total else 0,
        })
    return {
        "total": total, "partes": partes, "pagado": partes[0],
        "comision": base.pagados().aggregate(t=Sum("comision"))["t"] or 0,
    }


# --- Público -----------------------------------------------------------------

def landing(request):
    return render(request, "publico/landing.html", {"planes": PLANES})


class Ingresar(LoginView):
    template_name = "publico/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


@login_required
def inicio(request):
    return redirect(INICIO_POR_ROL[request.user.rol])


# --- Corredor ----------------------------------------------------------------

@solo_corredor
def panel(request):
    corredor, hoy, periodo = request.user, timezone.localdate(), mes_actual()
    propiedades_qs = corredor.propiedades_a_cargo
    total = propiedades_qs.count()
    arrendadas = propiedades_qs.filter(arrendatario__isnull=False).count()

    desde = sumar_meses(periodo, -5)
    por_mes = {
        fila["periodo"]: fila
        for fila in cobros_de(corredor).pagados().filter(periodo__gte=desde).values("periodo")
        .order_by("periodo").annotate(monto=Sum(F("canon") + F("gastos_comunes")), comisiones=Sum("comision"))
    }
    historial = []
    for n in range(6):
        mes = sumar_meses(desde, n)
        fila = por_mes.get(mes, {})
        historial.append({"mes": mes, "monto": fila.get("monto", 0), "comisiones": fila.get("comisiones", 0)})
    # Tope "redondo" para que las líneas de referencia caigan en números limpios.
    maximo = max(h["monto"] for h in historial)
    paso = next((p for p in (250_000, 500_000, 1_000_000, 2_000_000, 2_500_000, 5_000_000, 10_000_000,
                             25_000_000, 50_000_000) if p * 4 >= maximo), maximo // 4 + 1)
    for h in historial:
        h["alto"] = round(h["monto"] * 100 / (paso * 4), 1)

    return render(request, "corredor/panel.html", {
        "seccion": "panel", "hoy": hoy, "periodo": periodo,
        "resumen": resumen_mes(corredor, periodo),
        "total": total, "arrendadas": arrendadas, "disponibles": total - arrendadas,
        "ocupacion": round(arrendadas * 100 / total) if total else 0,
        "historial": historial, "escala": [paso * n for n in (4, 3, 2, 1, 0)],
        "atrasados": cobros_de(corredor).atrasados().order_by("vencimiento")[:5],
        "deuda": suma_total(cobros_de(corredor).atrasados()),
        "proximos": cobros_de(corredor).pendientes().order_by("vencimiento")[:5],
        "contratos": propiedades_qs.filter(
            arrendatario__isnull=False, fin_contrato__gte=hoy,
            fin_contrato__lte=hoy + timedelta(days=90),
        ).select_related("arrendatario").order_by("fin_contrato")[:4],
    })


@solo_corredor
def propiedades(request):
    qs = request.user.propiedades_a_cargo.select_related("propietario", "arrendatario")
    filtros = {k: request.GET.get(k, "").strip() for k in ("q", "tipo", "estado")}
    if filtros["q"]:
        consulta = Q()
        for campo in ("direccion", "comuna", "propietario__first_name", "propietario__last_name",
                      "arrendatario__first_name", "arrendatario__last_name"):
            consulta |= Q(**{f"{campo}__icontains": filtros["q"]})
        qs = qs.filter(consulta)
    if filtros["tipo"] in Propiedad.Tipo.values:
        qs = qs.filter(tipo=filtros["tipo"])
    if filtros["estado"] in ("arrendada", "disponible"):
        qs = qs.filter(arrendatario__isnull=filtros["estado"] == "disponible")

    lista = list(qs)
    # Una propiedad puede estar arrendada y, además, tener deuda: se marca en la tarjeta.
    con_deuda = set(cobros_de(request.user).atrasados().values_list("propiedad_id", flat=True))
    for p in lista:
        p.con_deuda = p.pk in con_deuda
    return render(request, "corredor/propiedades.html", {
        "seccion": "propiedades", "lista": lista, "filtros": filtros, "tipos": Propiedad.Tipo.choices,
        "hay_filtros": any(filtros.values()),
        "total": request.user.propiedades_a_cargo.count(),
    })


@solo_corredor
def propiedad(request, pk):
    prop = get_object_or_404(
        Propiedad.objects.select_related("propietario", "arrendatario"), pk=pk, corredor=request.user
    )
    return render(request, "corredor/propiedad.html", {
        "seccion": "propiedades", "p": prop,
        "cobros": prop.cobros.select_related("arrendatario")[:12],
        "correos": CorreoEnviado.objects.filter(cobro__propiedad=prop)[:5],
        "deuda": suma_total(prop.cobros.atrasados()),
    })


@solo_corredor
def propiedad_form(request, pk=None):
    prop = get_object_or_404(Propiedad, pk=pk, corredor=request.user) if pk else Propiedad(corredor=request.user)
    form = PropiedadForm(request.POST or None, instance=prop, corredor=request.user)
    if request.method == "POST" and form.is_valid():
        prop = form.save()
        messages.success(request, "Cambios guardados." if pk else "Propiedad agregada a tu cartera.")
        return redirect("propiedad", prop.pk)
    return render(request, "corredor/propiedad_form.html", {"seccion": "propiedades", "form": form, "pk": pk})


@solo_corredor
def propiedad_eliminar(request, pk):
    prop = get_object_or_404(Propiedad, pk=pk, corredor=request.user)
    if request.method == "POST":
        prop.delete()
        messages.success(request, f"Eliminaste {prop.direccion}.")
        return redirect("propiedades")
    return render(request, "corredor/propiedad_eliminar.html", {
        "seccion": "propiedades", "p": prop, "n_cobros": prop.cobros.count(),
    })


@solo_corredor
def cobros(request):
    periodo = leer_periodo(request.GET.get("mes"))
    base = cobros_de(request.user).filter(periodo=periodo)
    estado = request.GET.get("estado", "")
    filtrados = {"pagado": base.pagados, "pendiente": base.pendientes, "atrasado": base.atrasados}.get(estado, base.all)()
    return render(request, "corredor/cobros.html", {
        "seccion": "cobros", "periodo": periodo, "estado": estado,
        "anterior": sumar_meses(periodo, -1), "siguiente": sumar_meses(periodo, 1),
        "lista": filtrados.annotate(n_correos=Count("correos")).order_by("vencimiento", "pk"),
        "resumen": resumen_mes(request.user, periodo),
        "n_total": base.count(), "n_impagos": base.impagos().count(),
        # Solo se generan cobros del mes en curso o del siguiente.
        "faltan": sin_cobro(request.user, periodo).count()
        if mes_actual() <= periodo <= sumar_meses(mes_actual(), 1) else 0,
    })


def url_cobros(periodo):
    return f"{reverse('cobros')}?mes={periodo:%Y-%m}"


@solo_corredor
@require_POST
def cobros_generar(request):
    periodo = leer_periodo(request.POST.get("mes"))
    if not mes_actual() <= periodo <= sumar_meses(mes_actual(), 1):
        messages.error(request, "Solo puedes generar cobros del mes actual o del siguiente.")
        return redirect("cobros")
    nuevos = [Cobro.para(p, periodo) for p in sin_cobro(request.user, periodo)]
    Cobro.objects.bulk_create(nuevos, ignore_conflicts=True)
    messages.success(request, f"Cobros generados: {len(nuevos)}.")
    return redirect(url_cobros(periodo))


@solo_corredor
@require_POST
def cobro_pago(request, pk):
    """Registra el pago, o lo deshace si ya estaba pagado."""
    cobro = get_object_or_404(cobros_de(request.user), pk=pk)
    cobro.fecha_pago = None if cobro.fecha_pago else timezone.localdate()
    cobro.save(update_fields=["fecha_pago"])
    if cobro.fecha_pago:
        messages.success(request, f"Pago de {cobro.arrendatario} registrado.")
    else:
        messages.info(request, f"El cobro de {cobro.arrendatario} volvió a quedar sin pagar.")
    return volver(request, url_cobros(cobro.periodo))


@solo_corredor
def cobro_avisar(request, pk):
    """Vista previa y envío de un correo a partir de una plantilla."""
    cobro = get_object_or_404(cobros_de(request.user), pk=pk)
    plantillas = request.user.plantillas.all()
    elegida = request.POST.get("plantilla") or request.GET.get("plantilla")
    if elegida and elegida.isdecimal():
        plantilla = get_object_or_404(plantillas, pk=elegida)
    else:
        plantilla = correos.plantilla_sugerida(cobro) or plantillas.first()
    if plantilla is None:
        messages.error(request, "Primero crea una plantilla de correo.")
        return redirect("plantilla_nueva")
    if request.method == "POST":
        try:
            correos.enviar(plantilla, cobro)
        except (SMTPException, OSError):
            messages.error(request, "El servidor de correo no respondió y el aviso no se envió. Intenta de nuevo.")
        else:
            messages.success(request, f"Aviso enviado a {cobro.arrendatario}.")
            return redirect(url_cobros(cobro.periodo))
    asunto, cuerpo = correos.redactar(plantilla, cobro)
    return render(request, "corredor/avisar.html", {
        "seccion": "cobros", "cobro": cobro, "plantillas": plantillas, "plantilla": plantilla,
        "asunto": asunto, "cuerpo": cuerpo, "previos": cobro.correos.all(),
    })


@solo_corredor
@require_POST
def cobros_avisar(request):
    """Avisa a todos los impagos del mes: recordatorio o aviso de atraso, según corresponda."""
    periodo = leer_periodo(request.POST.get("mes"))
    enviados = omitidos = 0
    for cobro in cobros_de(request.user).filter(periodo=periodo).impagos():
        plantilla = correos.plantilla_sugerida(cobro)
        if not plantilla:
            omitidos += 1
            continue
        try:
            correos.enviar(plantilla, cobro)
            enviados += 1
        except (SMTPException, OSError):
            omitidos += 1
    if enviados:
        messages.success(request, f"Avisos enviados: {enviados}.")
    if omitidos:
        messages.error(
            request, f"No se enviaron {omitidos} avisos. Revisa que tengas una plantilla de recordatorio y otra de atraso."
        )
    return redirect(url_cobros(periodo))


@solo_corredor
def personas(request):
    contactos = request.user.contactos.annotate(
        n_propiedades=Count("propiedades", distinct=True), n_arriendos=Count("arriendos", distinct=True)
    )
    return render(request, "corredor/personas.html", {
        "seccion": "personas",
        "grupos": [
            ("Propietarios", contactos.filter(rol=Rol.PROPIETARIO).prefetch_related("propiedades")),
            ("Arrendatarios", contactos.filter(rol=Rol.ARRENDATARIO).prefetch_related("arriendos")),
        ],
    })


@solo_corredor
def persona_form(request, pk=None):
    persona = get_object_or_404(request.user.contactos, pk=pk) if pk else Usuario(corredor=request.user)
    form = PersonaForm(request.POST or None, instance=persona, initial={"rol": request.GET.get("rol")})
    if request.method == "POST" and form.is_valid():
        persona = form.save(commit=False)
        if not pk:
            persona.rol = form.cleaned_data["rol"]
        persona.save()
        messages.success(request, "Cambios guardados." if pk else f"Agregaste a {persona}. Ya puedes asociar este contacto a una propiedad.")
        return redirect("personas")
    return render(request, "corredor/persona_form.html", {"seccion": "personas", "form": form, "pk": pk})


@solo_corredor
def correos_vista(request):
    return render(request, "corredor/correos.html", {
        "seccion": "correos", "plantillas": request.user.plantillas.all(),
        "enviados": CorreoEnviado.objects.filter(cobro__propiedad__corredor=request.user)
        .select_related("cobro__arrendatario")[:15],
    })


@solo_corredor
def plantilla_form(request, pk=None):
    plantilla = (
        get_object_or_404(PlantillaCorreo, pk=pk, corredor=request.user) if pk
        else PlantillaCorreo(corredor=request.user)
    )
    form = PlantillaForm(request.POST or None, instance=plantilla)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Plantilla guardada.")
        return redirect("correos")
    ejemplo = {k: v[1] for k, v in correos.VARIABLES.items()}
    ejemplo["corredor"], ejemplo["telefono_corredor"] = str(request.user), request.user.telefono
    return render(request, "corredor/plantilla_form.html", {
        "seccion": "correos", "form": form, "pk": pk,
        "variables": [(k, v[0]) for k, v in correos.VARIABLES.items()], "ejemplo": ejemplo,
    })


@solo_corredor
@require_POST
def plantilla_eliminar(request, pk):
    get_object_or_404(PlantillaCorreo, pk=pk, corredor=request.user).delete()
    messages.success(request, "Plantilla eliminada.")
    return redirect("correos")


# --- Portales de consulta ----------------------------------------------------

@solo_rol(Rol.PROPIETARIO)
def portal_propietario(request):
    periodo = mes_actual()
    lista = list(request.user.propiedades.select_related("arrendatario", "corredor"))
    del_mes = {c.propiedad_id: c for c in Cobro.objects.filter(propiedad__in=lista, periodo=periodo)}
    for p in lista:
        p.cobro_mes = del_mes.get(p.pk)
    historial = Cobro.objects.filter(propiedad__in=lista).pagados().select_related("propiedad")
    return render(request, "portal/propietario.html", {
        "lista": lista, "periodo": periodo, "historial": historial[:8],
        "recibido": sum(c.liquidacion for c in del_mes.values() if c.fecha_pago),
        "por_recibir": sum(c.liquidacion for c in del_mes.values() if not c.fecha_pago),
    })


@solo_rol(Rol.ARRENDATARIO)
def portal_arrendatario(request):
    mis_cobros = request.user.cobros.select_related("propiedad__corredor")
    return render(request, "portal/arrendatario.html", {
        "arriendos": request.user.arriendos.select_related("corredor"),
        "proximo": mis_cobros.impagos().order_by("vencimiento").first(),
        "historial": mis_cobros.pagados()[:8],
    })
