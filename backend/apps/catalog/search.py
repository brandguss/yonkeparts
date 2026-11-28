"""
Búsqueda tolerante para autopartes, igual en SQLite (desarrollo) y PostgreSQL (producción):

- Sin acentos ni mayúsculas: "suspension" encuentra "Suspensión".
- Singular y plural: "balatas" encuentra "Balata"; "luces" encuentra "luz"; "motores" encuentra "motor".
- Sinónimos de como se dice en México y la frontera: "mofle" encuentra "silenciador", "calavera" encuentra
  "stop", "marcha" encuentra "motor de arranque"…
- Números de parte con o sin guiones: "12345-AB" = "12345AB".

Cada pieza guarda su texto ya normalizado (Part.search_text y Part.search_title) al guardarse, así la
búsqueda es un simple "contiene" sobre ese texto.
"""
import re
import unicodedata

# Grupos de sinónimos (en forma normalizada y en singular). Una palabra de un grupo encuentra a todas las demás.
SYNONYM_GROUPS = [
    ["calavera", "stop", "luz trasera"],
    ["faro", "farol", "optica", "faro delantero"],
    ["mofle", "silenciador", "escape"],
    ["marcha", "arrancador", "motor de arranque"],
    ["alternador", "generador"],
    ["balata", "pastilla de freno"],
    ["amortiguador", "shock"],
    ["defensa", "fascia", "parachoque", "bumper", "facia"],
    ["cofre", "capo", "capot"],
    ["cajuela", "maletero", "baul", "porton"],
    ["salpicadera", "guardafango", "aleta"],
    ["espejo", "retrovisor"],
    ["llanta", "neumatico"],
    ["rin", "aro"],
    ["transmision", "trasmision", "caja de velocidad"],
    ["clutch", "embrague", "cloch", "cluch"],
    ["flecha", "semieje", "junta homocinetica"],
    ["computadora", "ecu", "ecm", "pcm", "modulo de motor"],
    ["tablero", "dashboard"],
    ["motor", "maquina"],
    ["radiador", "enfriador"],
    ["ventilador", "fan", "abanico"],
    ["bujia", "spark plug"],
    ["volante", "timon"],
    ["cremallera", "caja de direccion"],
    ["parabrisa", "vidrio delantero"],
    ["medallon", "vidrio trasero"],
    ["elevador", "elevavidrio", "regulador de ventana"],
    ["chapa", "cerradura"],
    ["manija", "jaladera"],
    ["horquilla", "brazo de control", "tijera"],
    ["muelle", "ballesta"],
    ["volkswagen", "vw"],
    ["chevrolet", "gm"],
    ["mercedes", "benz"],
]

_IRREGULAR = {"luces": "luz", "cruces": "cruz"}
_VOWELS = set("aeiou")


def normalize(text):
    """Minúsculas, sin acentos y solo letras, números y espacios."""
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def singular(word):
    """
    Raíz que comparten singular y plural (se aplica igual a lo que se guarda y a lo que se busca):
    motor/motores → motor · escape/escapes → escap · luz/luces → luz · rin/rines → rin · balata/balatas → balata
    """
    if word in _IRREGULAR:
        return _IRREGULAR[word]
    if len(word) <= 3 or word.isdigit():
        return word
    if word.endswith("ces"):
        return word[:-3] + "z"
    if word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 3 and word.endswith("e") and word[-2] not in _VOWELS:
        word = word[:-1]
    return word


def _stem_phrase(text):
    return " ".join(singular(w) for w in normalize(text).split())


# Mapa palabra/frase → texto con todo su grupo (ya en singular)
_GROUP_TEXT = {}
for group in SYNONYM_GROUPS:
    stems = [_stem_phrase(term) for term in group]
    joined = " ".join(stems)
    for stem in stems:
        _GROUP_TEXT[stem] = joined


def index_text(*parts):
    """Texto que se guarda en la pieza: normalizado, en singular y con los sinónimos agregados."""
    words = []
    for part in parts:
        if not part:
            continue
        raw = str(part)
        words.extend(singular(w) for w in normalize(raw).split())
        # Números de parte: también sin separadores ("12345-AB" → "12345ab")
        compact = re.sub(r"[^a-z0-9]", "", normalize(raw))
        if compact and any(c.isdigit() for c in compact) and len(compact) <= 30:
            words.append(compact)
    text = " ".join(words)
    extra = []
    for stem, group in _GROUP_TEXT.items():
        # Coincidencia de palabra completa (o frase) dentro del texto; cada grupo se agrega una vez
        if group not in extra and re.search(rf"(^| ){re.escape(stem)}( |$)", text):
            extra.append(group)
    return f" {text} {' '.join(extra)} ".replace("  ", " ")


def query_terms(query, limit=8):
    """Palabras de la búsqueda ya normalizadas y en singular, sin palabras de relleno."""
    stop = {"de", "del", "la", "el", "los", "las", "para", "con", "y", "a", "en", "un", "una", "por"}
    terms = [singular(w) for w in normalize(query).split() if w not in stop]
    return terms[:limit]
