// @ts-check
/**
 * Pruebas en el navegador de YonkeParts.
 * Levanta su propio backend (puerto 8100, base de datos de prueba) y su propio frontend (puerto 5180),
 * así que no choca con lo que tengas corriendo en 8000 y 5173.
 */
const { defineConfig, devices } = require("@playwright/test");

const PY = process.env.PYTHON || "python";

module.exports = defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  // Un escenario a la vez: comparten la misma base de datos de prueba
  workers: 1,
  fullyParallel: false,
  retries: 0,
  reporter: [
    ["list"],
    ["html", { outputFolder: "resultados/navegador-html", open: "never" }],
    ["./reporte/reporter.js", { salida: "resultados/navegador.json" }],
  ],
  use: {
    baseURL: "http://127.0.0.1:5180",
    locale: "es-MX",
    timezoneId: "America/Ciudad_Juarez",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "computadora", use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 900 } }, grepInvert: /@solo-celular/ },
    { name: "celular", use: { ...devices["Pixel 7"] }, grep: /@celular|@solo-celular/ },
  ],
  webServer: [
    {
      command: `${PY} servidor_pruebas.py --puerto 8100 --nombre e2e`,
      url: "http://127.0.0.1:8100/api/health/",
      timeout: 180_000,
      reuseExistingServer: false,
      stdout: "ignore",
      stderr: "ignore",
    },
    {
      command: "npx vite --port 5180 --strictPort --host 127.0.0.1",
      cwd: "../frontend",
      url: "http://127.0.0.1:5180",
      timeout: 120_000,
      reuseExistingServer: false,
      env: { VITE_BACKEND: "http://127.0.0.1:8100" },
      stdout: "ignore",
      stderr: "ignore",
    },
  ],
});
