/**
 * Campo de precio con separador de miles mientras escribes: 20000 → "20,000".
 * El valor que recibe y devuelve (onValue) es el número limpio como texto ("20000" o "20000.50").
 */
export function formatThousands(raw) {
  if (raw === "" || raw === null || raw === undefined) return "";
  const [int, dec] = String(raw).split(".");
  const withCommas = int.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return dec !== undefined ? `${withCommas}.${dec}` : withCommas;
}

export function cleanMoney(text) {
  let value = String(text).replace(/[^\d.]/g, "");
  const firstDot = value.indexOf(".");
  if (firstDot !== -1) value = value.slice(0, firstDot + 1) + value.slice(firstDot + 1).replace(/\./g, "").slice(0, 2);
  return value.replace(/^0+(?=\d)/, "");
}

export default function MoneyInput({ id, value, onValue, placeholder = "0", required, ...rest }) {
  return (
    <div className="input-prefix">
      <span>$</span>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        autoComplete="off"
        placeholder={placeholder}
        required={required}
        value={formatThousands(value)}
        onChange={(e) => onValue(cleanMoney(e.target.value))}
        {...rest}
      />
    </div>
  );
}
