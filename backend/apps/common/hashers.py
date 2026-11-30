"""Hasher de contraseñas para el sitio de demostración.

El plan gratis de Render da 0.1 CPU y 512 MB de RAM. Con los parámetros normales de Argon2
(100 MB de memoria por intento) cada inicio de sesión tardaría varios segundos y podría
quedarse sin memoria. Aquí se usa Argon2id con los parámetros mínimos que recomienda OWASP
(19 MiB, 2 pasadas, 1 hilo): sigue siendo seguro y responde rápido en una máquina chica.

Solo se activa con DEMO_MODE=True (ver config/settings.py). Producción sigue igual.
"""
from django.contrib.auth.hashers import Argon2PasswordHasher


class DemoArgon2PasswordHasher(Argon2PasswordHasher):
    # Mismo nombre de algoritmo: Django lee los parámetros guardados en cada hash,
    # así que las contraseñas siguen siendo válidas si luego se cambia de hasher.
    time_cost = 2
    memory_cost = 19456  # KiB = 19 MiB
    parallelism = 1
