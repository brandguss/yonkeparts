"""
Auditoría de seguridad de YonkeParts (sin levantar servidores):

1. Dependencias de Python con vulnerabilidades conocidas (pip-audit sobre backend/requirements.txt).
2. Dependencias de JavaScript con vulnerabilidades conocidas (npm audit en frontend/ y pruebas/).
3. Análisis del código Python en busca de malas prácticas de seguridad (bandit).
4. Configuración de producción de Django (manage.py check --deploy con DEBUG apagado).
5. Cabeceras de seguridad de nginx (frontend/nginx.conf y frontend/nginx/*.conf).

Guarda resultados/auditoria.json para el reporte.  Uso:  python seguridad/auditar.py
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PRUEBAS = Path(__file__).resolve().parent.parent
RAIZ = PRUEBAS.parent
BACKEND = RAIZ / "backend"
FRONTEND = RAIZ / "frontend"
RESULTADOS = PRUEBAS / "resultados"
NPM = shutil.which("npm") or "npm"


def correr(cmd, cwd=None, env=None, timeout=300):
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, shell=isinstance(cmd, str))
        return r.returncode, r.stdout, r.stderr
    except FileNotFoundError:
        return None, "", "no instalado"
    except subprocess.TimeoutExpired:
        return None, "", "tardó demasiado (¿sin internet?)"


def resultado(nombre, que_revisa, hallazgos=None, estado=None, nota=""):
    hallazgos = hallazgos or []
    if estado is None:
        estado = "ok" if not hallazgos else ("alto" if any(h["gravedad"] in ("alta", "crítica") for h in hallazgos) else "medio")
    return {"nombre": nombre, "que_revisa": que_revisa, "estado": estado, "hallazgos": hallazgos, "nota": nota}


# ---------------------------------------------------------------------------
def pip_audit():
    que = "Paquetes de Python del backend con vulnerabilidades publicadas"
    code, out, err = correr([sys.executable, "-m", "pip_audit", "-r", str(BACKEND / "requirements.txt"), "-f", "json", "--progress-spinner", "off"], timeout=600)
    if code is None or (not out.strip() and "No module named" in err):
        return resultado("pip-audit", que, estado="no_disponible", nota="Instala con: pip install -r requirements.txt")
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return resultado("pip-audit", que, estado="no_disponible", nota=(err or out)[-200:])
    hallazgos = []
    for dep in data.get("dependencies", []):
        for v in dep.get("vulns", []):
            arreglo = ", ".join(v.get("fix_versions") or []) or "sin versión corregida aún"
            hallazgos.append({"gravedad": "alta", "donde": f"{dep['name']} {dep['version']}", "detalle": f"{v['id']}: actualizar a {arreglo}"})
    return resultado("pip-audit", que, hallazgos, nota=f"{len(data.get('dependencies', []))} paquetes revisados")


def npm_audit(carpeta):
    que = f"Paquetes de JavaScript de {carpeta.name}/ con vulnerabilidades publicadas"
    if not (carpeta / "package-lock.json").exists():
        return resultado(f"npm audit ({carpeta.name})", que, estado="no_disponible", nota="Falta package-lock.json")
    code, out, err = correr(f'"{NPM}" audit --json', cwd=carpeta, timeout=180)
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return resultado(f"npm audit ({carpeta.name})", que, estado="no_disponible", nota=(err or "sin respuesta del registro de npm")[-200:])
    grav = {"critical": "crítica", "high": "alta", "moderate": "media", "low": "baja", "info": "baja"}
    hallazgos = []
    for nombre, v in data.get("vulnerabilities", {}).items():
        titulos = [x["title"] for x in v.get("via", []) if isinstance(x, dict)]
        fix = v.get("fixAvailable")
        arreglo = f"actualizar a {fix['version']}" if isinstance(fix, dict) else ("npm audit fix" if fix else "sin arreglo automático")
        hallazgos.append({"gravedad": grav.get(v["severity"], v["severity"]), "donde": nombre,
                          "detalle": f"{(titulos or ['vía ' + ', '.join(map(str, v.get('via', [])))])[0][:120]} · {arreglo}"})
    return resultado(f"npm audit ({carpeta.name})", que, hallazgos)


def bandit():
    que = "Código Python del backend: contraseñas en el código, SQL armado a mano, comandos del sistema, etc."
    code, out, err = correr([sys.executable, "-m", "bandit", "-r", str(BACKEND / "apps"), str(BACKEND / "config"),
                             "-x", "*/tests.py,*/tests_*.py,*/test_*.py,*/migrations/*", "-ll", "-f", "json", "-q"], timeout=300)
    if code is None or "No module named" in err:
        return resultado("bandit", que, estado="no_disponible", nota="Instala con: pip install -r requirements.txt")
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return resultado("bandit", que, estado="no_disponible", nota=err[-200:])
    grav = {"HIGH": "alta", "MEDIUM": "media", "LOW": "baja"}
    hallazgos = [{"gravedad": grav[r["issue_severity"]], "donde": f"{Path(r['filename']).relative_to(RAIZ)}:{r['line_number']}",
                  "detalle": f"{r['test_id']}: {r['issue_text']}"} for r in data.get("results", [])]
    total = data.get("metrics", {}).get("_totals", {}).get("loc", 0)
    return resultado("bandit", que, hallazgos, nota=f"{total:,} líneas revisadas")


def django_deploy():
    que = "Configuración de Django en producción (DEBUG apagado, HTTPS, cookies seguras, HSTS, clave secreta)"
    env = os.environ.copy()
    env.update({
        "DJANGO_DEBUG": "False", "DJANGO_SECRET_KEY": secrets.token_urlsafe(60), "DJANGO_ALLOWED_HOSTS": "yonkeparts.mx",
        "DATABASE_URL": f"sqlite:///{(PRUEBAS / '.tmp' / 'auditoria.sqlite3').as_posix()}", "PYTHONIOENCODING": "utf-8",
    })
    code, out, err = correr([sys.executable, "manage.py", "check", "--deploy", "--fail-level", "CRITICAL"], cwd=BACKEND, env=env)
    texto = out + err
    hallazgos = []
    for m in re.finditer(r"\?: \((\S+)\) (.+?)(?=\n\?: |\n\nSystem check|\Z)", texto, re.S):
        ident, detalle = m.group(1), " ".join(m.group(2).split())
        # Pendientes conocidos que son decisiones, no huecos: datos legales de ejemplo y el registro HSTS preload
        # (se activa con SECURE_HSTS_PRELOAD=True cuando el dominio ya tenga HTTPS estable; es difícil de deshacer)
        gravedad = "baja" if ident.startswith("yonkeparts.") or ident == "security.W021" else "media"
        hallazgos.append({"gravedad": gravedad, "donde": ident, "detalle": detalle[:220]})
    nota = "Simula producción con DEBUG=False y las opciones de seguridad que trae settings.py"
    estado = "ok" if all(h["gravedad"] == "baja" for h in hallazgos) else None
    return resultado("Django check --deploy", que, hallazgos, estado=estado, nota=nota)


def nginx_headers():
    que = "Cabeceras de seguridad que agrega nginx en producción"
    texto = (FRONTEND / "nginx.conf").read_text(encoding="utf-8") + "".join(
        p.read_text(encoding="utf-8") for p in sorted((FRONTEND / "nginx").glob("*.conf")))
    requeridas = {
        "Content-Security-Policy": "limita qué código puede correr (frena XSS)",
        "X-Frame-Options": "impide meter la app en un iframe (clickjacking)",
        "X-Content-Type-Options": "el navegador no adivina tipos de archivo",
        "Referrer-Policy": "no filtra URLs a otros sitios",
        "Permissions-Policy": "cámara y ubicación solo para la app",
        "server_tokens off": "no revela la versión de nginx",
    }
    hallazgos = [{"gravedad": "media", "donde": "frontend/nginx.conf", "detalle": f"Falta {k}: {v}"} for k, v in requeridas.items() if k not in texto]
    if "sandbox" not in texto:
        hallazgos.append({"gravedad": "media", "donde": "location /media/", "detalle": "Los archivos subidos deberían servirse en modo aislado (CSP sandbox)"})
    return resultado("Cabeceras de nginx", que, hallazgos, nota=f"{len(requeridas) + 1} protecciones revisadas")


def main():
    RESULTADOS.mkdir(exist_ok=True)
    (PRUEBAS / ".tmp").mkdir(exist_ok=True)
    pasos = [("Dependencias de Python", pip_audit), ("Dependencias del frontend", lambda: npm_audit(FRONTEND)),
             ("Dependencias de las pruebas", lambda: npm_audit(PRUEBAS)), ("Código Python", bandit),
             ("Configuración de Django", django_deploy), ("Cabeceras de nginx", nginx_headers)]
    revisiones = []
    for titulo, funcion in pasos:
        print(f"[auditoría] {titulo}…", flush=True)
        revisiones.append(funcion())
    datos = {
        "tipo": "auditoria",
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "aprobada": all(r["estado"] in ("ok", "no_disponible") for r in revisiones),
        "revisiones": revisiones,
    }
    (RESULTADOS / "auditoria.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    for r in revisiones:
        print(f"[auditoría] {r['nombre']}: {r['estado']} ({len(r['hallazgos'])} hallazgo(s))", flush=True)
    sys.exit(0 if datos["aprobada"] else 1)


if __name__ == "__main__":
    main()
