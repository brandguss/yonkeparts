"""
Levanta un backend de YonkeParts SOLO para pruebas automáticas, con datos demo recién creados.

- Base de datos y fotos aparte: pruebas/.tmp/<nombre>/ (tu backend/db.sqlite3 y backend/media no se tocan).
- Límites de peticiones muy altos: los robots hacen muchas peticiones seguidas desde la misma IP.
- Pago protegido encendido y facturación de prueba.

Uso:
    python servidor_pruebas.py --puerto 8100 --nombre e2e
    python servidor_pruebas.py --puerto 8200 --nombre carga
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

PRUEBAS = Path(__file__).resolve().parent
BACKEND = PRUEBAS.parent / "backend"
SIN_LIMITE = "1000000/min"


def entorno(carpeta: Path) -> dict:
    env = os.environ.copy()
    env.update({
        "DATABASE_URL": f"sqlite:///{(carpeta / 'pruebas.sqlite3').as_posix()}",
        "MEDIA_ROOT": str(carpeta / "media"),
        "DJANGO_DEBUG": "True",
        "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
        "PROTECTED_PAYMENT_ENABLED": "True",
        "INVOICING_PROVIDER": "mock",
        "PAYMENT_GATEWAY": "mock",
        "SENTRY_DSN": "",
        "EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
        "PYTHONUNBUFFERED": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    for scope in ("ANON", "USER", "LOGIN", "REGISTER", "PAYMENT", "PICKUP", "LEAD", "IMPORT"):
        env[f"THROTTLE_{scope}"] = SIN_LIMITE
    return env


def manage(env, *args):
    print(f"[pruebas] python manage.py {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, "manage.py", *args], cwd=BACKEND, env=env, check=True, stdout=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--puerto", type=int, default=8100)
    parser.add_argument("--nombre", default="e2e", help="Carpeta dentro de pruebas/.tmp/")
    args = parser.parse_args()

    carpeta = PRUEBAS / ".tmp" / args.nombre
    shutil.rmtree(carpeta, ignore_errors=True)  # Siempre empieza desde cero
    carpeta.mkdir(parents=True)
    env = entorno(carpeta)

    manage(env, "migrate", "--noinput")
    manage(env, "createcachetable")
    manage(env, "seed_demo")
    print(f"[pruebas] Backend de pruebas listo en http://127.0.0.1:{args.puerto}", flush=True)
    # Servidor: waitress (8 hilos, parecido a gunicorn en producción y funciona en Windows) si está instalado;
    # si no, el runserver de Django. Se queda corriendo hasta que Playwright, correr_carga.py o Ctrl+C lo detienen;
    # al detener este script se apaga también el servidor (si no, queda ocupando el puerto).
    try:
        import waitress  # noqa: F401

        comando = [sys.executable, "-m", "waitress", f"--listen=127.0.0.1:{args.puerto}", "--threads=8", "config.wsgi:application"]
        print("[pruebas] Servidor: waitress (8 hilos)", flush=True)
    except ImportError:
        comando = [sys.executable, "manage.py", "runserver", f"127.0.0.1:{args.puerto}", "--noreload"]
        print("[pruebas] Servidor: runserver (instala waitress para números más parecidos a producción)", flush=True)
    hijo = subprocess.Popen(comando, cwd=BACKEND, env=env)

    def apagar(*_):
        hijo.terminate()
        try:
            hijo.wait(timeout=10)
        except subprocess.TimeoutExpired:
            hijo.kill()
        sys.exit(0)

    signal.signal(signal.SIGTERM, apagar)
    if hasattr(signal, "SIGBREAK"):  # Windows
        signal.signal(signal.SIGBREAK, apagar)
    try:
        hijo.wait()
    except KeyboardInterrupt:
        apagar()


if __name__ == "__main__":
    main()
