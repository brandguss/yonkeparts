"""
Carga masiva de piezas desde CSV o Excel (.xlsx).

Columnas (la primera fila son los encabezados; el orden no importa, mayúsculas y acentos tampoco):
  titulo*, categoria*, precio*, existencia, condicion, marca, modelo, anio_desde, anio_hasta,
  motor, numero_parte, posicion, descripcion
Las fotos se agregan después desde "Mis piezas".
"""
import csv
import io
import unicodedata

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from .models import Category, Make, Part

COLUMNS = [
    ("titulo", "Título de la pieza (mínimo 5 letras)", "Alternador Nissan Tsuru"),
    ("categoria", "Nombre de la categoría", "Sistema eléctrico"),
    ("precio", "Precio en pesos, sin signo", "1200"),
    ("existencia", "Piezas disponibles (1 si se deja vacío)", "1"),
    ("condicion", "usado, nuevo o reconstruido", "usado"),
    ("marca", "Marca del auto", "Nissan"),
    ("modelo", "Modelo del auto", "Tsuru"),
    ("anio_desde", "Año inicial", "2001"),
    ("anio_hasta", "Año final", "2017"),
    ("motor", "Motor", "1.6L"),
    ("numero_parte", "Número de parte (OEM)", "23100-5M000"),
    ("posicion", "delantera, trasera, izquierda, derecha…", ""),
    ("descripcion", "Detalles, estado, garantía", "Probado, 30 días de garantía"),
]
REQUIRED = ["titulo", "categoria", "precio"]


def _norm(text):
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return text.strip().lower().replace(" ", "_").replace("ñ", "n")


def template_csv():
    """Plantilla con encabezados, una fila de ejemplo y BOM para que Excel respete los acentos."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([c[0] for c in COLUMNS])
    writer.writerow([c[2] for c in COLUMNS])
    return "﻿" + out.getvalue()


def read_rows(uploaded):
    """Devuelve una lista de dicts con encabezados normalizados. Acepta .csv (coma o punto y coma) y .xlsx."""
    name = uploaded.name.lower()
    if name.endswith(".xlsx"):
        from openpyxl import load_workbook

        sheet = load_workbook(uploaded, read_only=True, data_only=True).active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [_norm(h) for h in rows[0]]
        return [dict(zip(headers, ["" if v is None else v for v in row])) for row in rows[1:] if any(v not in (None, "") for v in row)]
    if name.endswith(".csv"):
        raw = uploaded.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")  # Excel en español guarda CSV en Windows-1252
        dialect = csv.Sniffer().sniff(text.splitlines()[0] if text else ",", delimiters=",;\t")
        reader = csv.DictReader(io.StringIO(text), dialect=dialect)
        reader.fieldnames = [_norm(h) for h in reader.fieldnames or []]
        return [r for r in reader if any((v or "").strip() for v in r.values())]
    raise ValueError("Sube un archivo .csv o .xlsx.")


def _lookup(model, value):
    value = str(value or "").strip()
    if not value:
        return None
    return model.objects.filter(Q(name__iexact=value) | Q(slug__iexact=_norm(value).replace("_", "-"))).first()


def _int(value):
    value = str(value or "").strip()
    if not value:
        return None
    return int(float(value))  # Excel puede mandar 2001.0


def row_to_payload(row, store_id, address_id):
    """Convierte una fila en datos para PartWriteSerializer. Lanza ValueError con un mensaje claro."""
    missing = [c for c in REQUIRED if not str(row.get(c, "")).strip()]
    if missing:
        raise ValueError(f"Falta: {', '.join(missing)}.")
    category = _lookup(Category, row.get("categoria"))
    if category is None:
        raise ValueError(f"No existe la categoría «{row.get('categoria')}».")
    make = _lookup(Make, row.get("marca"))
    if row.get("marca") and make is None:
        raise ValueError(f"No reconocemos la marca «{row.get('marca')}».")
    condition = _norm(row.get("condicion") or "usado")
    if condition not in Part.Condition.values:
        raise ValueError("Condición inválida: usa usado, nuevo o reconstruido.")
    position = _norm(row.get("posicion") or "")
    if position not in Part.Position.values:
        raise ValueError(f"Posición inválida «{row.get('posicion')}».")
    try:
        price = str(row.get("precio")).replace("$", "").replace(",", "").strip()
        stock = _int(row.get("existencia")) or 1
        year_from, year_to = _int(row.get("anio_desde")), _int(row.get("anio_hasta"))
    except (TypeError, ValueError):
        raise ValueError("Precio, existencia y años deben ser números.") from None
    return {
        "title": str(row["titulo"]).strip()[:150],
        "category": category.id,
        "make": make.id if make else None,
        "vehicle_model": str(row.get("modelo") or "").strip()[:60],
        "year_from": year_from,
        "year_to": year_to,
        "engine": str(row.get("motor") or "").strip()[:40],
        "part_number": str(row.get("numero_parte") or "").strip()[:60],
        "condition": condition,
        "position": position,
        "description": str(row.get("descripcion") or "").strip(),
        "price": price,
        "stock": stock,
        "store": store_id,
        "address": address_id,
    }


def import_parts(request, uploaded, store_id=None, address_id=None, preview=False):
    """
    Procesa el archivo fila por fila. En vista previa no guarda nada.
    Devuelve {"created": n, "errors": [{"row": 2, "title": "...", "error": "..."}], "total": n}
    """
    from .serializers import PartWriteSerializer

    rows = read_rows(uploaded)
    max_rows = settings.YP["IMPORT_MAX_ROWS"]
    if len(rows) > max_rows:
        raise ValueError(f"El archivo tiene {len(rows)} filas; el máximo por archivo es {max_rows}.")
    created, errors, ok_rows = 0, [], []
    for index, row in enumerate(rows, start=2):  # Fila 1 = encabezados
        title = str(row.get("titulo", "")).strip()
        try:
            payload = row_to_payload(row, store_id, address_id)
        except ValueError as exc:
            errors.append({"row": index, "title": title, "error": str(exc)})
            continue
        serializer = PartWriteSerializer(data=payload, context={"request": request})
        if not serializer.is_valid():
            first = next(iter(serializer.errors.values()))
            message = first[0] if isinstance(first, list) else str(first)
            errors.append({"row": index, "title": title, "error": str(message)})
            continue
        if preview:
            ok_rows.append(index)
            continue
        with transaction.atomic():
            serializer.save()
        created += 1
    return {"total": len(rows), "created": created, "valid": len(ok_rows) if preview else created, "errors": errors, "preview": preview}
