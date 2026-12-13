# Llavero: demo de administración de arriendos

Demo en Django para corredores de propiedades: página de inicio con planes, ingreso para el corredor,
panel de resumen, propiedades, cobros y plantillas de correo. Todos los datos son ficticios.

## Cómo ejecutarla

```bash
python3 -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_demo
python manage.py runserver
```

Abre <http://127.0.0.1:8000>.

Ingresa con el botón **Entrar a la demo**, o con el usuario `corredor` y la clave `demo1234`.
Propietarios y arrendatarios son contactos de la cartera: no tienen acceso al sistema.

## Antes de cada presentación

```bash
python manage.py cargar_demo
```

Borra lo que se haya cambiado en la cartera de la demo y recrea los datos con fechas relativas a hoy,
de modo que siempre haya pagos al día, por vencer y atrasados.

## Recorrido sugerido

1. **Resumen**: el estado del mes de un vistazo, sin perseguir a nadie.
2. La excepción, un arrendatario que no paga: **Avisar** abre el correo ya escrito con sus datos.
3. **Correos**: edita una plantilla y mira la vista previa en vivo.
4. **Cobros**: registra un pago y vuelve al resumen para ver el cambio.
5. **Propiedades**: agrega una y asocia propietario y arrendatario.

## Qué cambiar y dónde

| Qué | Dónde |
|---|---|
| Nombre de la marca | variable `MARCA` (o `config/settings.py`) |
| Planes y precios | `gestion/planes.py` |
| Colores | variables al inicio de `gestion/static/css/estilo.css` |
| Datos ficticios | `gestion/management/commands/cargar_demo.py` |
| Imagen del panel en la página de inicio | `gestion/static/img/panel.png` |

## Variables de entorno (todas opcionales en local)

| Variable | Uso |
|---|---|
| `DEBUG` | `False` en un servidor público |
| `SECRET_KEY` | Obligatoria si `DEBUG=False` |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | Dominio del sitio, separados por coma. El segundo lleva `https://` |
| `CONTACTO_EMAIL`, `CONTACTO_WHATSAPP` | Si se definen, aparecen en la página de inicio |
| `MODO_DEMO` | `False` oculta el acceso rápido del login |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Envío real de correos |

Sin `EMAIL_HOST`, los correos se muestran en la consola y quedan en el historial, pero no se envían.

Para publicarla: `python manage.py collectstatic` y `gunicorn config.wsgi`.

## Pruebas

```bash
python manage.py test
```
