from django import template
from django.utils.html import format_html, format_html_join

register = template.Library()


@register.filter
def clp(valor):
    """1250000 → $1.250.000"""
    return "$" + f"{int(valor or 0):,}".replace(",", ".")


@register.filter
def clp_corto(valor):
    """12400000 → $12,4 M"""
    valor = int(valor or 0)
    if valor < 1_000_000:
        return clp(valor)
    return f"${valor / 1_000_000:.1f} M".replace(".0 ", " ").replace(".", ",")


PALETAS = [
    ("#dcebed", "#0b4f5c"), ("#fde6dc", "#b44920"), ("#e6ecd9", "#55702b"),
    ("#e3e6f3", "#44528f"), ("#f8ebcb", "#96701a"),
]


@register.simple_tag
def fachada(propiedad):
    """Ilustración simple de la propiedad: evita depender de fotos en la demo."""
    n = propiedad.pk or 0
    fondo, color = PALETAS[n % len(PALETAS)]
    if propiedad.tipo == "CASA":
        formas = format_html(
            '<path d="M62 74 100 42l38 32v46H62z" fill="{0}"/><path d="M54 78 100 38l46 40" fill="none" '
            'stroke="{0}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
            '<rect x="93" y="92" width="16" height="28" fill="{1}"/><rect x="72" y="84" width="13" height="13" fill="#ffd27a"/>'
            '<rect x="117" y="84" width="13" height="13" fill="{1}"/>'
            '<circle cx="168" cy="98" r="13" fill="{0}" opacity=".45"/><path d="M168 98v22" stroke="{0}" stroke-width="3"/>',
            color, fondo,
        )
    else:
        pisos = 5 + n % 3
        alto = pisos * 14 + 8
        ventanas = format_html_join(
            "", '<rect x="{}" y="{}" width="9" height="8" fill="{}"/>',
            (
                (80 + c * 15, 120 - alto + 8 + p * 14, "#ffd27a" if (p * 3 + c + n) % 4 == 0 else fondo)
                for p in range(pisos - 1) for c in range(3)
            ),
        )
        formas = format_html(
            '<rect x="40" y="76" width="32" height="44" fill="{0}" opacity=".35"/>'
            '<rect x="128" y="62" width="30" height="58" fill="{0}" opacity=".22"/>'
            '<rect x="72" y="{1}" width="56" height="{2}" fill="{0}"/>{3}<rect x="94" y="108" width="12" height="12" fill="{4}"/>',
            color, 120 - alto, alto, ventanas, fondo,
        )
    return format_html(
        '<svg class="fachada" viewBox="0 0 200 132" preserveAspectRatio="xMidYMax slice" aria-hidden="true">'
        '<rect width="200" height="132" fill="{}"/>{}<rect y="120" width="200" height="12" fill="{}" opacity=".18"/></svg>',
        fondo, formas, color,
    )


@register.simple_tag
def icono(nombre):
    return format_html('<svg class="ico" aria-hidden="true"><use href="#i-{}"/></svg>', nombre)
