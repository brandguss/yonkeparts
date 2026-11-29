"""
Corre todas las pruebas automáticas y arma el reporte, aunque alguna falle:
    1. Navegador (Playwright): computadora y celular.
    2. Carga (Locust): usuarios virtuales.
    3. Reporte: resultados/REPORTE.html y resultados/REPORTE.md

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
    navegador = paso("1/3 Pruebas en el navegador", f'"{NPX}" playwright test')
    carga = paso("2/3 Prueba de carga", [sys.executable, "carga/correr_carga.py"])
    paso("3/3 Reporte", [sys.executable, "reporte/generar_reporte.py"])
    sys.exit(0 if navegador == 0 and carga == 0 else 1)


if __name__ == "__main__":
    main()
