# Sitio de demostración en Render (gratis)

Un solo servicio con todo adentro: React + nginx + Django + SQLite. Sirve para enseñar la app
con un enlace, no para operar de verdad.

## Cómo queda
- Enlace tipo `https://yonkeparts-demo.onrender.com` con HTTPS.
- Arriba aparece el aviso **«Sitio de demostración»** con las cuentas de prueba
  (contraseña de todas: `Demo12345!`). Pagos con tarjetas de prueba (`4242 4242 4242 4242`)
  y facturas de prueba.
- Los datos vienen precargados en la imagen. Cuando Render duerme o reinicia el servicio,
  todo lo que alguien haya cambiado (registros, piezas, pedidos, fotos) se borra y vuelve al demo limpio.

## Limitaciones del plan gratis
- Se duerme tras 15 minutos sin visitas; la primera visita después tarda cerca de 1 minuto en despertar.
  Ábrelo tú un minuto antes de enseñarlo.
- Sin correos reales, sin inicio de sesión con Google y sin tareas programadas.
- Si pasan semanas sin desplegar, algunas fechas del demo envejecen (anuncios o solicitudes vencidas).
  Se refresca con **Manual Deploy → Deploy latest commit**.

## Pasos (una sola vez)
1. Entra a https://render.com y crea cuenta con tu GitHub.
2. **New → Blueprint** y elige el repositorio `brandguss/yonkeparts`.
3. Render lee `render.yaml`, muestra el servicio `yonkeparts-demo` en plan **Free**. Da clic en **Apply**.
4. Espera a que el build termine (5–10 minutos la primera vez) y abre el enlace que te da.

Cada `git push` a `main` vuelve a desplegar solo.

## Probarlo en tu compu antes (opcional, necesita Docker Desktop)
```
cd C:\Proyectos\yonkeparts
docker build -f Dockerfile.demo -t yonkeparts-demo .
docker run --rm -p 8080:10000 -e SECURE_SSL_REDIRECT=False -e SECURE_COOKIES=False yonkeparts-demo
```
Abre http://localhost:8080
