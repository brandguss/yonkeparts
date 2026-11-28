/**
 * Tarifa del Pago protegido (fija). Debe coincidir con PROTECTED_FEE_PERCENT y PROTECTED_FEE_MIN
 * de backend/config/settings.py; el servidor siempre recalcula el monto al cobrar.
 */
export const PROTECTED_FEE_PERCENT = 6;
export const PROTECTED_FEE_MIN = 25;

/** Texto corto para mostrar la regla: "6%, mínimo $25". */
export const FEE_TEXT = `${PROTECTED_FEE_PERCENT}%, mínimo $${PROTECTED_FEE_MIN}`;

/** Misma regla que el servidor: porcentaje del total con mínimo, redondeado a centavos. */
export function protectedFee(amount) {
  const value = Number(amount) || 0;
  if (value <= 0) return 0;
  return Math.max(Math.round(value * PROTECTED_FEE_PERCENT) / 100, PROTECTED_FEE_MIN);
}
