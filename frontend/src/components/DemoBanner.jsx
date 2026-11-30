/**
 * Aviso del sitio de demostración. Solo aparece si el build se hizo con VITE_DEMO=1
 * (Dockerfile.demo). Muestra las cuentas de prueba para que quien lo revise entre directo.
 */
import { useState } from "react";

const CUENTAS = [
  ["vendedor", "yonke con plan Yonke"],
  ["comprador", "cliente que compra"],
  ["empleado", "trabajador del yonke"],
  ["moderador", "revisa reportes"],
  ["admin", "administrador del sitio"],
];
const PASSWORD = "Demo12345!";

export default function DemoBanner() {
  const [abierto, setAbierto] = useState(false);
  if (import.meta.env.VITE_DEMO !== "1") return null;

  return (
    <div className="demo-banner" role="note">
      <p>
        <strong>Sitio de demostración.</strong> Los pagos y facturas son de prueba y los datos se
        reinician solos.{" "}
        <button type="button" className="demo-banner-toggle" onClick={() => setAbierto(!abierto)} aria-expanded={abierto}>
          {abierto ? "Ocultar cuentas" : "Ver cuentas de prueba"}
        </button>
      </p>
      {abierto && (
        <div className="demo-banner-cuentas">
          <ul>
            {CUENTAS.map(([usuario, rol]) => (
              <li key={usuario}>
                <code>{usuario}</code> <span>{rol}</span>
              </li>
            ))}
          </ul>
          <p>
            Contraseña de todas: <code>{PASSWORD}</code> · Tarjeta de prueba: <code>4242 4242 4242 4242</code>
          </p>
        </div>
      )}
    </div>
  );
}
