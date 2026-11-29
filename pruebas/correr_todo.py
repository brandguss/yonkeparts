"""
Corre todas las pruebas automáticas y arma el reporte, aunque alguna falle:
    1. Navegador (Playwright): funcionalidad, roles y permisos, e intentos de ataque; en computadora y celular.
    2. Auditoría de seguridad: dependencias vulnerables, análisis del código y configuración de producción.
    3. Carga (Locust): usuarios virtuales.
    4. Reporte: resultados/REPORTE.html y resultados/REPORTE.md

Uso:  python correr_todo.py            (o  npm run todo)
"""
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NPX = shutil.which("npx") or "npx"


def paso(titulo, comando):
    print(f"\n=== {titulo} ===", flush=True)
    return subprocess.run(comando, cwd=AQUI, shell=isinstance(comando, str)).returncode


def main():
    navegador = paso("1/4 Pruebas en el navegador (funcionalidad, roles y ataques)", f'"{NPX}" playwright test')
    auditoria = paso("2/4 Auditoría de seguridad", [sys.executable, "seguridad/auditar.py"])
    carga = paso("3/4 Prueba de carga", [sys.executable, "carga/correr_carga.py"])
    paso("4/4 Reporte", [sys.executable, "reporte/generar_reporte.py"])
    sys.exit(0 if navegador == 0 and auditoria == 0 and carga == 0 else 1)


if __name__ == "__main__":
    main()
