"""
SEO y vista previa al compartir.

- /seo/partes/<id>, /seo/tiendas/<slug>, /seo/paquetes/<id>, /seo/autos/<id>:
  HTML mínimo con título, descripción, foto y precio (Open Graph) para WhatsApp, Facebook, Telegram, X…
  nginx manda aquí solo a esos robots (ver frontend/nginx.conf); las personas reciben la app normal.
- /sitemap.xml y /robots.txt para Google.
"""
from django.conf import settings
from django.http import Http404, HttpResponse
from django.utils.html import escape
from django.views.decorators.cache import cache_page

SITE_NAME = "YonkeParts"
DEFAULT_DESCRIPTION = "Autopartes nuevas y usadas de yonkes y tiendas de tu ciudad. Pregunta directo por WhatsApp."


def absolute(url):
    if not url:
        return ""
    if url.startswith("http"):
        return url
    return f"{settings.FRONTEND_URL}{url if url.startswith('/') else '/' + url}"


def _money(value):
    return f"${float(value):,.0f} MXN"


def _short(text, limit=180):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


DEFAULT_IMAGE = "/og-default.png"  # frontend/public/og-default.png (1200 × 630)


def render_share_page(*, title, description, path, image="", price=None, kind="website"):
    url = absolute(path)
    image = image or DEFAULT_IMAGE
    meta = [
        ("og:site_name", SITE_NAME), ("og:type", kind), ("og:title", title), ("og:description", description),
        ("og:url", url), ("og:locale", "es_MX"),
    ]
    if image:
        meta += [("og:image", absolute(image)), ("og:image:alt", title)]
    if price is not None:
        meta += [("product:price:amount", f"{float(price):.2f}"), ("product:price:currency", "MXN")]
    tags = "\n".join(f'<meta property="{k}" content="{escape(v)}">' for k, v in meta)
    html = f"""<!DOCTYPE html>
<html lang="es-MX">
<head>
<meta charset="utf-8">
<title>{escape(title)} · {SITE_NAME}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{escape(url)}">
{tags}
<meta name="twitter:card" content="{'summary_large_image' if image else 'summary'}">
<meta name="twitter:title" content="{escape(title)}">
<meta name="twitter:description" content="{escape(description)}">
{f'<meta name="twitter:image" content="{escape(absolute(image))}">' if image else ''}
</head>
<body>
<h1>{escape(title)}</h1>
<p>{escape(description)}</p>
<p><a href="{escape(url)}">Ver en {SITE_NAME}</a></p>
</body>
</html>"""
    return HttpResponse(html, content_type="text/html; charset=utf-8")


def _image_url(obj):
    image = getattr(obj, "main_image", None)
    if image is None:
        return ""
    field = getattr(image, "image", image)
    try:
        return field.url if field else ""
    except ValueError:
        return ""


@cache_page(60 * 10)
def part_share(request, pk):
    from apps.catalog.models import Part
    from apps.catalog.views import PUBLIC_Q

    part = Part.objects.with_listing_data().filter(PUBLIC_Q, pk=pk).first()
    if not part:
        raise Http404
    where = ", ".join(x for x in (part.location_city, part.location_state) if x)
    bits = [_money(part.final_price), part.get_condition_display() if hasattr(part, "get_condition_display") else "", where]
    seller = part.store.name if part.store_id else part.seller.username
    description = _short(" · ".join(b for b in bits if b) + f". Vende {seller}. " + (part.description or ""))
    return render_share_page(title=part.title, description=description, path=f"/partes/{part.pk}",
                             image=_image_url(part), price=part.final_price, kind="product")


@cache_page(60 * 10)
def store_share(request, slug):
    from apps.stores.models import Store

    store = Store.objects.filter(slug=slug, is_active=True).first()
    if not store:
        raise Http404
    logo = store.logo.url if store.logo else ""
    count = store.parts.filter(status="activa", stock__gt=0).count() if hasattr(store, "parts") else 0
    description = _short(f"{count} piezas publicadas. " + (store.description or DEFAULT_DESCRIPTION))
    return render_share_page(title=store.name, description=description, path=f"/tiendas/{store.slug}", image=logo)


@cache_page(60 * 10)
def bundle_share(request, pk):
    from apps.catalog.models import Bundle

    bundle = Bundle.objects.filter(pk=pk, status=Bundle.Status.ACTIVE).select_related("store", "seller").first()
    if not bundle:
        raise Http404
    description = _short(f"Paquete a {_money(bundle.price)}. " + (bundle.description or ""))
    return render_share_page(title=bundle.title, description=description, path=f"/paquetes/{bundle.pk}",
                             image=_image_url(bundle), price=bundle.price, kind="product")


@cache_page(60 * 10)
def vehicle_share(request, pk):
    from apps.vehicles.models import VehicleListing

    listing = VehicleListing.objects.public().select_related("make").prefetch_related("images").filter(pk=pk).first()
    if not listing:
        raise Http404
    first = listing.images.first()
    image = first.image.url if first and first.image else ""
    description = _short(f"{_money(listing.price)} · {listing.get_condition_display()}. " + (listing.description or ""))
    return render_share_page(title=listing.title, description=description, path=f"/autos/{listing.pk}",
                             image=image, price=listing.price, kind="product")


@cache_page(60 * 60)
def sitemap(request):
    """Páginas públicas para Google: inicio, secciones, piezas, tiendas, paquetes y autos (máx. 45,000)."""
    from apps.catalog.models import Bundle, Part
    from apps.catalog.views import PUBLIC_Q
    from apps.stores.models import Store
    from apps.vehicles.models import VehicleListing

    rows = [("/", None), ("/buscar", None), ("/tiendas", None), ("/autos", None), ("/vender", None)]
    rows += [(f"/partes/{pk}", ts) for pk, ts in Part.objects.filter(PUBLIC_Q).order_by("-updated_at").values_list("pk", "updated_at")[:40000]]
    rows += [(f"/tiendas/{slug}", ts) for slug, ts in Store.objects.filter(is_active=True).values_list("slug", "updated_at")]
    rows += [(f"/paquetes/{pk}", ts) for pk, ts in Bundle.objects.filter(status=Bundle.Status.ACTIVE).values_list("pk", "updated_at")[:2000]]
    rows += [(f"/autos/{pk}", ts) for pk, ts in VehicleListing.objects.public().values_list("pk", "updated_at")[:3000]]
    items = "\n".join(
        f"<url><loc>{escape(absolute(path))}</loc>" + (f"<lastmod>{ts:%Y-%m-%d}</lastmod>" if ts else "") + "</url>"
        for path, ts in rows
    )
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>\n'
    return HttpResponse(xml, content_type="application/xml")


def robots(request):
    lines = [
        "User-agent: *",
        # Páginas privadas o sin valor para buscadores
        *[f"Disallow: {p}" for p in ("/panel", "/admin", "/carrito", "/checkout", "/mis-compras", "/pedidos", "/ticket",
                                     "/notificaciones", "/login", "/registro", "/api/", "/django-admin/")],
        f"Sitemap: {settings.FRONTEND_URL}/sitemap.xml",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")
