"""
Junta los resultados de las pruebas en un solo reporte de éxitos y fallos:
    resultados/REPORTE.md    (para leer en VS Code o GitHub)
    resultados/REPORTE.html  (para abrir en el navegador)

Lee resultados/navegador.json (Playwright) y resultados/carga.json (Locust). Si falta alguno, lo indica.
Uso:  python reporte/generar_reporte.py
"""
import html
import json
from datetime import datetime
from pathlib import Path

RESULTADOS = Path(__file__).resolve().parent.parent / "resultados"
PROYECTOS = {"computadora": "Computadora", "celular": "Celular"}
SEMAFORO = {"verde": "🟢", "amarillo": "🟡", "rojo": "🔴"}


def leer(nombre):
    ruta = RESULTADOS / nombre
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def fecha(iso):
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime("%d/%m/%Y %H:%M")
    except (ValueError, AttributeError):
        return iso or ""


def veredicto(nav, carga):
    partes = []
    if nav:
        partes.append(nav["fallos"] == 0)
    if carga:
        partes.append(carga["aprobado"])
    if not partes:
        return "SIN DATOS", "Todavía no hay resultados. Corre `npm run pruebas` y `npm run carga`."
    if all(partes):
        return "TODO EN ORDEN", "Todas las pruebas pasaron."
    return "HAY FALLOS", "Revisa los fallos de abajo: cada uno dice qué se esperaba y qué pasó."


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
def markdown(nav, carga):
    titulo, resumen = veredicto(nav, carga)
    md = [f"# Reporte de pruebas de YonkeParts", "", f"**Resultado: {titulo}.** {resumen}", "",
          f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}.", ""]

    md += ["## Pruebas en el navegador", ""]
    if not nav:
        md += ["No hay resultados. Corre `npm run pruebas`.", ""]
    else:
        md += [f"{nav['exitos']} de {nav['total']} escenarios pasaron · {nav['fallos']} fallaron · "
               f"{nav['duracion_s']} s · {fecha(nav['fecha'])}", "",
               "| | Dispositivo | Escenario | Tiempo |", "|---|---|---|---|"]
        for e in nav["escenarios"]:
            icono = "✅" if e["exito"] else ("⏭️" if e["estado"] == "omitido" else "❌")
            md.append(f"| {icono} | {PROYECTOS.get(e['proyecto'], e['proyecto'])} | {e['titulo']} | {e['duracion_s']} s |")
        fallos = [e for e in nav["escenarios"] if not e["exito"] and e["estado"] != "omitido"]
        if fallos:
            md += ["", "### Detalle de los fallos", ""]
            for e in fallos:
                md += [f"**❌ {e['titulo']}** ({PROYECTOS.get(e['proyecto'], e['proyecto'])}, {e['ubicacion']})", "", "```", e["error"], "```"]
                for a in e["adjuntos"]:
                    md.append(f"- {a['nombre']}: `{a['ruta']}`")
                md.append("")
            md += ["Para ver paso a paso qué hizo el robot: `npx playwright show-report resultados/navegador-html`.", ""]
    md.append("")

    md += ["## Prueba de carga (usuarios virtuales)", ""]
    if not carga:
        md += ["No hay resultados. Corre `npm run carga`.", ""]
    else:
        t = carga["total"] or {}
        lim = carga["limites"]
        md += [f"**{'✅ Aprobada' if carga['aprobado'] else '❌ Con problemas'}** · {carga['usuarios']} usuarios al mismo tiempo durante "
               f"{carga['duracion_s']} s contra {carga['host']} ({carga['servidor']}) · {fecha(carga['fecha'])}", "",
               f"- Peticiones: **{t.get('peticiones', 0):,}** ({t.get('por_segundo', 0)} por segundo)",
               f"- Con error: **{t.get('errores_pct', 0)} %** (límite: menos de {lim['errores_pct']} %)",
               f"- 95 de cada 100 respuestas tardaron menos de **{t.get('p95_ms', 0)} ms** (límite: {lim['p95_ms']} ms)",
               f"- La mitad tardó menos de **{t.get('mediana_ms', 0)} ms**", "",
               "| | Acción | Peticiones | Errores | Mediana | p95 | Máximo |", "|---|---|---|---|---|---|---|"]
        for f in carga["acciones"]:
            md.append(f"| {SEMAFORO[f['semaforo']]} | {f['accion']} | {f['peticiones']} | {f['errores_pct']} % | "
                      f"{f['mediana_ms']} ms | {f['p95_ms']} ms | {f['max_ms']} ms |")
        md += ["", f"🟢 p95 menor a {lim['p95_ms_amarillo']} ms · 🟡 entre {lim['p95_ms_amarillo']} y {lim['p95_ms']} ms · "
                   f"🔴 más de {lim['p95_ms']} ms o {lim['errores_pct']} % de errores", ""]
        if carga["errores"]:
            md += ["### Errores durante la carga", "", "| Acción | Error | Veces |", "|---|---|---|"]
            md += [f"| {e['accion']} | {e['error']} | {e['veces']} |" for e in carga["errores"]]
            md.append("")
        md += ["Gráficas detalladas: `resultados/carga.html`.", ""]
    return "\n".join(md)


# ---------------------------------------------------------------------------
# HTML (una sola página, sin dependencias)
# ---------------------------------------------------------------------------
CSS = """
:root { --ink:#1d2128; --muted:#5d6470; --line:#e3e1dd; --ok:#1f7a4d; --ok-bg:#e6f4ec; --bad:#b3261e; --bad-bg:#fbe9e7;
        --warn:#8a5a00; --warn-bg:#fff4dc; --accent:#ff9e20; }
* { box-sizing: border-box; }
body { margin: 0; font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--ink); background: #f7f6f4; }
main { max-width: 1040px; margin: 0 auto; padding: 32px 20px 64px; }
header { border-left: 6px solid var(--accent); padding: 4px 0 4px 18px; margin-bottom: 28px; }
h1 { font-size: 28px; margin: 0 0 4px; } h2 { font-size: 20px; margin: 36px 0 12px; } h3 { font-size: 16px; margin: 20px 0 8px; }
.muted { color: var(--muted); }
.verdict { display: inline-block; padding: 6px 14px; border-radius: 999px; font-weight: 700; margin: 8px 0; }
.verdict.ok { background: var(--ok-bg); color: var(--ok); } .verdict.bad { background: var(--bad-bg); color: var(--bad); }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 14px 0; }
.card { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; }
.card strong { display: block; font-size: 26px; line-height: 1.1; }
table { width: 100%; border-collapse: collapse; background: #fff; border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
th, td { text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { background: #f0eeea; font-size: 13px; color: var(--muted); font-weight: 600; }
tr:last-child td { border-bottom: 0; }
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.tag { display: inline-block; min-width: 64px; text-align: center; padding: 2px 8px; border-radius: 6px; font-size: 13px; font-weight: 600; }
.tag.ok { background: var(--ok-bg); color: var(--ok); } .tag.bad { background: var(--bad-bg); color: var(--bad); }
.tag.verde { background: var(--ok-bg); color: var(--ok); } .tag.amarillo { background: var(--warn-bg); color: var(--warn); }
.tag.rojo { background: var(--bad-bg); color: var(--bad); }
.fallo { background: #fff; border: 1px solid #f1c7c2; border-left: 5px solid var(--bad); border-radius: 10px; padding: 12px 16px; margin: 10px 0; }
pre { white-space: pre-wrap; background: #fbf8f7; padding: 10px; border-radius: 6px; font-size: 13px; margin: 8px 0 0; }
code { font-size: 13px; background: #efede9; padding: 1px 5px; border-radius: 4px; }
@media (max-width: 640px) { th:nth-child(4), td:nth-child(4), th:nth-child(6), td:nth-child(6) { display: none; } }
"""


def pagina(nav, carga):
    e = html.escape
    titulo, resumen = veredicto(nav, carga)
    ok = titulo == "TODO EN ORDEN"
    out = [f"<!DOCTYPE html><html lang='es-MX'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>"
           f"<title>Reporte de pruebas · YonkeParts</title><style>{CSS}</style></head><body><main>",
           "<header><h1>Reporte de pruebas de YonkeParts</h1>"
           f"<span class='verdict {'ok' if ok else 'bad'}'>{e(titulo)}</span>"
           f"<div class='muted'>{e(resumen)} Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}.</div></header>"]

    out.append("<h2>Pruebas en el navegador</h2>")
    if not nav:
        out.append("<p class='muted'>No hay resultados. Corre <code>npm run pruebas</code>.</p>")
    else:
        out.append("<div class='cards'>"
                   f"<div class='card'><strong>{nav['exitos']}/{nav['total']}</strong>escenarios pasaron</div>"
                   f"<div class='card'><strong>{nav['fallos']}</strong>fallaron</div>"
                   f"<div class='card'><strong>{nav['duracion_s']} s</strong>duración</div></div>")
        out.append("<table><thead><tr><th>Resultado</th><th>Dispositivo</th><th>Escenario</th><th class='num'>Tiempo</th></tr></thead><tbody>")
        for x in nav["escenarios"]:
            tag = "<span class='tag ok'>Éxito</span>" if x["exito"] else f"<span class='tag bad'>{e(x['estado'].capitalize())}</span>"
            out.append(f"<tr><td>{tag}</td><td>{e(PROYECTOS.get(x['proyecto'], x['proyecto']))}</td><td>{e(x['titulo'])}</td>"
                       f"<td class='num'>{x['duracion_s']} s</td></tr>")
        out.append("</tbody></table>")
        fallos = [x for x in nav["escenarios"] if not x["exito"] and x["estado"] != "omitido"]
        if fallos:
            out.append("<h3>Detalle de los fallos</h3>")
            for x in fallos:
                adj = "".join(f"<div class='muted'>{e(a['nombre'])}: <code>{e(a['ruta'])}</code></div>" for a in x["adjuntos"])
                out.append(f"<div class='fallo'><strong>{e(x['titulo'])}</strong> <span class='muted'>· "
                           f"{e(PROYECTOS.get(x['proyecto'], x['proyecto']))} · {e(x['ubicacion'])}</span><pre>{e(x['error'])}</pre>{adj}</div>")
            out.append("<p class='muted'>Para ver paso a paso qué hizo el robot: <code>npx playwright show-report resultados/navegador-html</code></p>")

    out.append("<h2>Prueba de carga (usuarios virtuales)</h2>")
    if not carga:
        out.append("<p class='muted'>No hay resultados. Corre <code>npm run carga</code>.</p>")
    else:
        t, lim = carga["total"] or {}, carga["limites"]
        out.append(f"<p class='muted'>{carga['usuarios']} usuarios al mismo tiempo durante {carga['duracion_s']} s contra "
                   f"<code>{e(carga['host'])}</code> ({e(carga['servidor'])}).</p>")
        out.append("<div class='cards'>"
                   f"<div class='card'><strong>{'Aprobada' if carga['aprobado'] else 'Con problemas'}</strong>resultado</div>"
                   f"<div class='card'><strong>{t.get('peticiones', 0):,}</strong>peticiones ({t.get('por_segundo', 0)}/s)</div>"
                   f"<div class='card'><strong>{t.get('errores_pct', 0)} %</strong>con error (límite {lim['errores_pct']} %)</div>"
                   f"<div class='card'><strong>{t.get('p95_ms', 0)} ms</strong>p95 (límite {lim['p95_ms']} ms)</div></div>")
        out.append("<table><thead><tr><th>Semáforo</th><th>Acción</th><th class='num'>Peticiones</th><th class='num'>Errores</th>"
                   "<th class='num'>Mediana</th><th class='num'>p95</th><th class='num'>Máximo</th></tr></thead><tbody>")
        for f in carga["acciones"]:
            out.append(f"<tr><td><span class='tag {f['semaforo']}'>{f['semaforo'].capitalize()}</span></td><td>{e(f['accion'])}</td>"
                       f"<td class='num'>{f['peticiones']}</td><td class='num'>{f['errores_pct']} %</td><td class='num'>{f['mediana_ms']} ms</td>"
                       f"<td class='num'>{f['p95_ms']} ms</td><td class='num'>{f['max_ms']} ms</td></tr>")
        out.append("</tbody></table>")
        out.append(f"<p class='muted'>p95: 95 de cada 100 respuestas tardaron menos que eso. Verde: menos de {lim['p95_ms_amarillo']} ms; "
                   f"amarillo: hasta {lim['p95_ms']} ms; rojo: más, o {lim['errores_pct']} % de errores. "
                   "Gráficas detalladas en <code>resultados/carga.html</code>.</p>")
        if carga["errores"]:
            out.append("<h3>Errores durante la carga</h3><table><thead><tr><th>Acción</th><th>Error</th><th class='num'>Veces</th></tr></thead><tbody>")
            out += [f"<tr><td>{e(x['accion'])}</td><td>{e(x['error'])}</td><td class='num'>{x['veces']}</td></tr>" for x in carga["errores"]]
            out.append("</tbody></table>")
    out.append("</main></body></html>")
    return "".join(out)


def main():
    RESULTADOS.mkdir(exist_ok=True)
    nav, carga = leer("navegador.json"), leer("carga.json")
    (RESULTADOS / "REPORTE.md").write_text(markdown(nav, carga), encoding="utf-8")
    (RESULTADOS / "REPORTE.html").write_text(pagina(nav, carga), encoding="utf-8")
    titulo, _ = veredicto(nav, carga)
    print(f"[reporte] {titulo}. Abre resultados/REPORTE.html o resultados/REPORTE.md")


if __name__ == "__main__":
    main()
