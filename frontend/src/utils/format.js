/** Formatos y etiquetas compartidas. */
const money = new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN" });

export const formatMoney = (value) => money.format(Number(value || 0));

// Las fechas sin hora ("2026-11-27") se interpretan como fecha local, no como medianoche UTC
const toDate = (value) => (/^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T12:00:00`) : new Date(value));

export const formatDate = (value, withTime = false) =>
  value
    ? toDate(value).toLocaleString("es-MX", {
        day: "numeric",
        month: "short",
        year: "numeric",
        ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
      })
    : "";

/** "Nissan Tsuru 1992–2017" */
export function fitment(part) {
  const make = typeof part.make === "object" ? part.make?.name : part.make;
  let years = "";
  if (part.year_from && part.year_to) years = part.year_from === part.year_to ? `${part.year_from}` : `${part.year_from}–${part.year_to}`;
  else if (part.year_from) years = `${part.year_from} en adelante`;
  else if (part.year_to) years = `hasta ${part.year_to}`;
  return [make, part.vehicle_model, years].filter(Boolean).join(" ") || "Universal";
}

export const ORDER_STEPS = [
  { status: "pagado", label: "Pagado", icon: "fa-receipt" },
  { status: "alistando", label: "Alistando pieza", icon: "fa-screwdriver-wrench" },
  { status: "lista", label: "Lista para recoger", icon: "fa-qrcode" },
  { status: "entregada", label: "Entregada", icon: "fa-handshake" },
];

export const ROLE_LABELS = { admin: "Administrador", moderator: "Moderador", user: "Usuario" };

export const timeAgo = (value) => {
  const seconds = (Date.now() - new Date(value).getTime()) / 1000;
  const units = [
    [86400 * 30, "mes", "meses"],
    [86400, "día", "días"],
    [3600, "hora", "horas"],
    [60, "minuto", "minutos"],
  ];
  for (const [size, one, many] of units) {
    const n = Math.floor(seconds / size);
    if (n >= 1) return `hace ${n} ${n === 1 ? one : many}`;
  }
  return "hace un momento";
};
