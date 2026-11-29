/**
 * Reportero de Playwright: guarda el resultado de cada escenario en resultados/navegador.json
 * (lo usa reporte/generar_reporte.py para armar el reporte de éxitos y fallos).
 */
const fs = require("fs");
const path = require("path");

const ESTADOS = { passed: "éxito", failed: "fallo", timedOut: "fallo (tiempo agotado)", skipped: "omitido", interrupted: "interrumpido" };

// Quita los códigos de color de la terminal de los mensajes de error
const limpiar = (texto = "") => texto.replace(/\u001b\[[0-9;]*m/g, "").trim();

class ReporteroYonkeParts {
  constructor(opciones = {}) {
    this.salida = opciones.salida || "resultados/navegador.json";
    this.escenarios = [];
    this.inicio = Date.now();
  }

  onTestEnd(test, result) {
    const [, proyecto, archivo, ...titulos] = test.titlePath();
    const error = result.errors?.[0];
    this.escenarios.push({
      proyecto,
      archivo: path.basename(archivo || ""),
      grupo: titulos.length > 1 ? titulos.slice(0, -1).join(" › ") : "",
      titulo: test.title.replace(/\s*@[\w-]+/g, ""),
      estado: ESTADOS[result.status] || result.status,
      exito: result.status === "passed",
      duracion_s: Math.round(result.duration / 100) / 10,
      error: error ? limpiar(error.message).split("\n").slice(0, 6).join("\n") : "",
      ubicacion: error?.location ? `${path.basename(error.location.file)}:${error.location.line}` : "",
      adjuntos: result.attachments.filter((a) => a.path).map((a) => ({ nombre: a.name, ruta: path.relative(process.cwd(), a.path) })),
    });
  }

  onEnd(result) {
    const exitos = this.escenarios.filter((e) => e.exito).length;
    const datos = {
      tipo: "navegador",
      fecha: new Date().toISOString(),
      duracion_s: Math.round((Date.now() - this.inicio) / 1000),
      estado_general: result.status,
      total: this.escenarios.length,
      exitos,
      fallos: this.escenarios.filter((e) => !e.exito && e.estado !== "omitido").length,
      escenarios: this.escenarios,
    };
    fs.mkdirSync(path.dirname(this.salida), { recursive: true });
    fs.writeFileSync(this.salida, JSON.stringify(datos, null, 2), "utf8");
  }
}

module.exports = ReporteroYonkeParts;
