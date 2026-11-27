/**
 * "Tokenizador" de tarjetas de PRUEBA (simula lo que hacen Stripe.js o Mercado Pago).
 * El número completo nunca se envía al backend: solo el token, la marca y los últimos 4.
 */
export const TEST_CARDS = [
  { number: "4242 4242 4242 4242", result: "Aprobada", token: "tok_approved" },
  { number: "4000 0000 0000 0002", result: "Rechazada por el banco", token: "tok_declined" },
  { number: "4000 0000 0000 9995", result: "Fondos insuficientes", token: "tok_insufficient_funds" },
  { number: "4000 0000 0000 0069", result: "Tarjeta vencida", token: "tok_expired_card" },
];

export const onlyDigits = (value) => value.replace(/\D/g, "");

/** Algoritmo de Luhn: valida que el número de tarjeta sea coherente. */
export function luhnValid(number) {
  const digits = onlyDigits(number);
  if (digits.length < 13 || digits.length > 19) return false;
  let sum = 0;
  let double = false;
  for (let i = digits.length - 1; i >= 0; i--) {
    let d = Number(digits[i]);
    if (double) {
      d *= 2;
      if (d > 9) d -= 9;
    }
    sum += d;
    double = !double;
  }
  return sum % 10 === 0;
}

export function cardBrand(number) {
  const d = onlyDigits(number);
  if (/^4/.test(d)) return "visa";
  if (/^(5[1-5]|2[2-7])/.test(d)) return "mastercard";
  if (/^3[47]/.test(d)) return "amex";
  return "tarjeta";
}

export const formatCardNumber = (value) =>
  onlyDigits(value)
    .slice(0, 19)
    .replace(/(\d{4})(?=\d)/g, "$1 ");

export const formatExpiry = (value) => {
  const d = onlyDigits(value).slice(0, 4);
  return d.length > 2 ? `${d.slice(0, 2)}/${d.slice(2)}` : d;
};

/** Valida el formulario y devuelve { token, card_brand, card_last4 } o lanza error con mensaje. */
export function tokenizeTestCard({ number, expiry, cvc, holder }) {
  if (!holder.trim()) throw new Error("Escribe el nombre como aparece en la tarjeta.");
  if (!luhnValid(number)) throw new Error("El número de tarjeta no es válido.");
  const [mm, yy] = expiry.split("/");
  const month = Number(mm);
  if (!month || month > 12 || !yy || yy.length !== 2) throw new Error("La fecha de vencimiento debe ser MM/AA.");
  const now = new Date();
  const expDate = new Date(2000 + Number(yy), month, 0, 23, 59);
  if (expDate < now) throw new Error("La tarjeta está vencida.");
  if (!/^\d{3,4}$/.test(cvc)) throw new Error("El CVC debe tener 3 o 4 dígitos.");

  const digits = onlyDigits(number);
  const test = TEST_CARDS.find((c) => onlyDigits(c.number) === digits);
  return {
    // Cualquier tarjeta que no sea de prueba se rechaza en modo pruebas
    token: test ? test.token : "tok_declined",
    card_brand: cardBrand(digits),
    card_last4: digits.slice(-4),
    holder_name: holder.trim(),
  };
}
