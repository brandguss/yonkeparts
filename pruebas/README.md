# Pruebas automáticas de YonkeParts

Pruebas de funcionalidad, permisos, seguridad y carga, con un reporte de éxitos y fallos:

| Tipo | Herramienta | Qué hace |
|---|---|---|
| **Roles y permisos** | Playwright | Cada rol hace lo suyo y **no** lo que no le toca (comprador, moderador, empleado, ayudante, particular). |
| **Ataques** | Playwright | 28 intentos de lo que haría un atacante: subirse de rol, ver datos ajenos, pagar menos, inyectar código, subir archivos maliciosos, leer archivos del servidor, sacar datos privados. |
| **Auditoría** | pip-audit, npm audit, bandit, Django | Dependencias con vulnerabilidades conocidas, malas prácticas en el código, configuración de producción y cabeceras de nginx. |
| **Navegador** | Playwright | Un robot abre Chrome (en computadora y como celular), da clics, escribe, sube fotos y revisa que todo salga bien. Si aparece un error de JavaScript o el servidor responde 500, el escenario falla. |
| **Carga** | Locust | Simula a muchas personas usando la app al mismo tiempo (visitantes, compradores y vendedores) y mide cuánto tarda cada acción. |

Las pruebas **no tocan tus datos**: levantan su propio backend con una base de datos nueva y datos demo en `pruebas/.tmp/`
(puertos 8100, 5180 y 8200), así que puedes tener tu app corriendo en 8000 y 5173 al mismo tiempo.

## Instalar (una sola vez)

```powershell
cd C:\Proyectos\yonkeparts\pruebas
npm install
npx playwright install chromium
pip install -r requirements.txt
```

Necesitas tener instalado lo del backend (`pip install -r C:\Proyectos\yonkeparts\backend\requirements.txt`) y lo del
frontend (`npm install` en `C:\Proyectos\yonkeparts\frontend`).

## Correr

```powershell
cd C:\Proyectos\yonkeparts\pruebas
npm run todo
```

Corre todo y deja el reporte en `C:\Proyectos\yonkeparts\pruebas\resultados\REPORTE.html` (ábrelo con doble clic) y
`REPORTE.md`. Tarda unos 4 minutos.

Por separado:

| Comando | Qué hace |
|---|---|
| `npm run pruebas` | Solo navegador (computadora y celular) |
| `npm run pruebas:ver` | Igual, pero **ves el navegador** mientras el robot trabaja |
| `npm run pruebas:celular` | Solo los escenarios de celular |
| `npm run pruebas:seguridad` | Solo roles, permisos e intentos de ataque |
| `npm run seguridad` | Solo la auditoría (dependencias, código, configuración) |
| `npm run carga` | Solo carga: 30 usuarios durante 60 s |
| `python carga\correr_carga.py --usuarios 150 --duracion 120` | Carga más pesada |
| `python carga\correr_carga.py --host http://localhost:8080` | Carga contra tu Docker (números más reales) |
| `npm run reporte` | Vuelve a armar el reporte con los últimos resultados |
| `npx playwright show-report resultados\navegador-html` | Ver paso a paso cada escenario (capturas, video y tiempo de cada clic) |
| `npm run grabar` | Abre un navegador y **graba lo que haces** como prueba nueva (con tu app corriendo en 5173) |

## Escenarios del navegador

| Archivo | Escenarios |
|---|---|
| `e2e/01-publico.spec.js` | Inicio, búsqueda tolerante (acentos, plurales, sinónimos), búsqueda sin resultados, detalle de pieza con WhatsApp, páginas públicas, vista previa al compartir, sitemap y robots |
| `e2e/02-cuentas.spec.js` | Crear cuenta aceptando Términos, iniciar sesión (y contraseña incorrecta), páginas privadas |
| `e2e/03-vendedor.spec.js` | Publicar con foto en 3 pasos, venta por fuera, datos fiscales, comprar publicidad y que el admin la apruebe |
| `e2e/04-comprador.spec.js` | Busco esta pieza de ida y vuelta, compra con tarjeta aprobada y con tarjeta rechazada |
| `e2e/05-celular.spec.js` | Botón «Tomar foto» y menú del panel en celular |
| `e2e/06-recorrido.spec.js` | Abre las 36 pantallas de comprador, vendedor, empleado y admin y revisa que ninguna truene |
| `e2e/07-roles.spec.js` | Comprador sin acceso al admin; moderador sin ingresos ni cambio de roles; empleado toma y alista un pedido; ayudante sin cancelar, asignar, editar piezas ni ver finanzas; plan Gratis con sus límites; nadie edita lo de otro |
| `e2e/08-seguridad.spec.js` | Escalada de privilegios, tokens falsos, datos de otros (pedidos, direcciones, facturas, anuncios, solicitudes), precios y pagos manipulados, XSS, inyección SQL, lectura de archivos del servidor, archivos maliciosos e imágenes «bomba», fugas de datos privados y saltarse la moderación |

Usuarios del demo para las pruebas: `admin`, `moderador`, `vendedor` (dueño, plan Pro), `empleado` (atiende y asigna),
`ayudante` (solo atiende pedidos), `particular` (sin tienda, plan Gratis) y `comprador`. Contraseña: `Demo12345!`.

Los marcados con `@celular` se corren también como celular (Pixel 7).

## Criterios de la prueba de carga

- **Errores:** menos de 1% de las peticiones.
- **Tiempo:** 95 de cada 100 respuestas (p95) en menos de 1.5 s. Verde < 0.8 s, amarillo hasta 1.5 s, rojo más.

Se cambian en `carga/correr_carga.py` (`LIMITES`). El servidor de pruebas usa waitress (8 hilos) y SQLite, en un solo
proceso: sirve para comparar entre versiones. Para saber cuánta gente aguanta el servidor real (gunicorn + PostgreSQL),
córrela contra Docker con `--host`.

Referencia medida en el servidor de pruebas:

| Usuarios a la vez | Errores | p95 | Resultado |
|---|---|---|---|
| 30 | 0 % | ~0.05 s | Aprobada |
| 150 | 0 % | ~0.26 s | Aprobada |
| 300 | 0 % | ~1.4 s | Lenta (límite de un solo proceso con SQLite) |

«Iniciar sesión» siempre es lo más lento (~0.8 s con 150 usuarios): la contraseña se verifica con un cálculo pesado a
propósito, para que sea muy costoso adivinarla. No se debe acelerar.

## Agregar un escenario

Copia uno parecido en `e2e/`. Usa los ayudantes de `e2e/ayudantes.js`:
`entrarComo(page, "vendedor")`, `comoVisitante(page)`, `esperarAviso(page, "texto")` y `api(request, usuario, "GET", "/ruta/")`.
Usuarios del demo: los 7 de arriba (contraseña `Demo12345!`).
