"""
Prueba de carga de YonkeParts con usuarios virtuales (Locust).

1. Levanta un backend de pruebas en el puerto 8200 con datos demo (o usa el que le indiques con --host).
2. Simula a muchas personas usando la app al mismo tiempo (ver locustfile.py).
3. Califica cada acción con semáforo y guarda resultados/carga.json y resultados/carga.html.

Uso:
    python carga/correr_carga.py                      # 30 usuarios durante 60 segundos
    python carga/correr_carga.py --usuarios 100 --duracion 120
    python carga/correr_carga.py --host http://localhost:8080   # contra tu Docker (números más reales)

Criterios (ajustables abajo en LIMITES):
- Errores: menos de 1 % de las peticiones.
- Tiempo: que 95 de cada 100 respuestas (p95) tarden menos de LIMITES["p95_ms"].
El servidor de pruebas usa waitress (o runserver si no está instalado) y SQLite: sirve para comparar entre
versiones; para saber cuánta gente aguanta el servidor real, corre contra Docker con --host.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

PRUEBAS = Path(__file__).resolve().parent.parent
RESULTADOS = PRUEBAS / "resultados"
LIMITES = {"errores_pct": 1.0, "p95_ms": 1500, "p95_ms_amarillo": 800}


def _hay_waitress():
    try:
        import waitress  # noqa: F401
        return True
    except ImportError:
        return False


def esperar(url, segundos=180):
    fin = time.time() + segundos
    while time.time() < fin:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(1)
    return False


def semaforo(fila):
    if fila["errores_pct"] >= LIMITES["errores_pct"] or fila["p95_ms"] >= LIMITES["p95_ms"]:
        return "rojo"
    if fila["p95_ms"] >= LIMITES["p95_ms_amarillo"]:
        return "amarillo"
    return "verde"


def leer_estadisticas(prefijo):
    filas, total = [], None
    with open(f"{prefijo}_stats.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            peticiones = int(r["Request Count"])
            fila = {
                "accion": r["Name"],
                "metodo": r["Type"],
                "peticiones": peticiones,
                "errores": int(r["Failure Count"]),
                "errores_pct": round(100 * int(r["Failure Count"]) / peticiones, 2) if peticiones else 0,
                "mediana_ms": round(float(r["Median Response Time"] or 0)),
                "p95_ms": round(float(r["95%"] or 0)) if r.get("95%") not in (None, "N/A", "") else 0,
                "max_ms": round(float(r["Max Response Time"] or 0)),
                "por_segundo": round(float(r["Requests/s"] or 0), 1),
            }
            fila["semaforo"] = semaforo(fila)
            if r["Name"] == "Aggregated":
                fila["accion"] = "Total"
                total = fila
            else:
                filas.append(fila)
    errores = []
    ruta_errores = Path(f"{prefijo}_failures.csv")
    if ruta_errores.exists():
        with open(ruta_errores, encoding="utf-8") as f:
            errores = [{"accion": r["Name"], "error": r["Error"][:200], "veces": int(r["Occurrences"])} for r in csv.DictReader(f)]
    return sorted(filas, key=lambda x: -x["p95_ms"]), total, errores


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--usuarios", type=int, default=30, help="Usuarios virtuales al mismo tiempo")
    parser.add_argument("--llegada", type=float, default=5, help="Usuarios nuevos por segundo al arrancar")
    parser.add_argument("--duracion", type=int, default=60, help="Segundos que dura la prueba")
    parser.add_argument("--host", default="", help="Servidor a probar (vacío = levanta uno de pruebas en el 8200)")
    args = parser.parse_args()

    RESULTADOS.mkdir(exist_ok=True)
    servidor = None
    host = args.host.rstrip("/")
    if not host:
        host = "http://127.0.0.1:8200"
        print("[carga] Levantando backend de pruebas en el puerto 8200 (datos demo nuevos)…", flush=True)
        servidor = subprocess.Popen(
            [sys.executable, str(PRUEBAS / "servidor_pruebas.py"), "--puerto", "8200", "--nombre", "carga"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    try:
        if not esperar(f"{host}/api/health/"):
            print(f"[carga] El servidor {host} no respondió. Revisa que esté corriendo.", flush=True)
            sys.exit(2)
        prefijo = str(RESULTADOS / "carga")
        print(f"[carga] {args.usuarios} usuarios virtuales durante {args.duracion} s contra {host}…", flush=True)
        inicio = datetime.now()
        subprocess.run(
            [sys.executable, "-m", "locust", "-f", str(Path(__file__).parent / "locustfile.py"), "--headless",
             "-u", str(args.usuarios), "-r", str(args.llegada), "-t", f"{args.duracion}s", "--host", host,
             "--csv", prefijo, "--html", f"{prefijo}.html", "--only-summary", "--loglevel", "WARNING"],
            check=False,
        )
        filas, total, errores = leer_estadisticas(prefijo)
        aprobado = bool(total) and total["semaforo"] != "rojo" and not any(f["semaforo"] == "rojo" for f in filas)
        datos = {
            "tipo": "carga",
            "fecha": inicio.isoformat(timespec="seconds"),
            "host": host,
            "servidor": ("pruebas con waitress" if _hay_waitress() else "desarrollo (runserver)") if servidor else "indicado por ti",
            "usuarios": args.usuarios,
            "duracion_s": args.duracion,
            "limites": LIMITES,
            "aprobado": aprobado,
            "total": total,
            "acciones": filas,
            "errores": errores,
        }
        (RESULTADOS / "carga.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[carga] Resultado: {'APROBADA' if aprobado else 'CON PROBLEMAS'} · {total['peticiones'] if total else 0} peticiones, "
              f"{total['errores_pct'] if total else 0}% con error, p95 {total['p95_ms'] if total else 0} ms", flush=True)
        sys.exit(0 if aprobado else 1)
    finally:
        if servidor:
            servidor.terminate()
            try:
                servidor.wait(timeout=10)
            except subprocess.TimeoutExpired:
                servidor.kill()
            # En Windows el runserver hijo puede quedar vivo: se cierra con el árbol de procesos
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(servidor.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
