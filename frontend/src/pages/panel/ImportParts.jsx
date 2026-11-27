/** Carga masiva: sube un Excel o CSV, revisa la vista previa y publica todas las piezas de una vez. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { addressApi, billingApi, importApi, storeApi } from "../../api/services";
import { EmptyState, Field, Loader } from "../../components/common";
import { useToast } from "../../context/ToastContext";

const COLUMNS = [
  ["titulo", "Sí", "Alternador Nissan Tsuru"],
  ["categoria", "Sí", "Sistema eléctrico"],
  ["precio", "Sí", "1200"],
  ["existencia", "No", "1"],
  ["condicion", "No", "usado, nuevo o reconstruido"],
  ["marca", "No", "Nissan"],
  ["modelo", "No", "Tsuru"],
  ["anio_desde / anio_hasta", "No", "2001 / 2017"],
  ["motor, numero_parte, posicion, descripcion", "No", "1.6L, 23100-5M000…"],
];

export default function ImportParts() {
  const toast = useToast();
  const [billing, setBilling] = useState(null);
  const [stores, setStores] = useState([]);
  const [addresses, setAddresses] = useState([]);
  const [form, setForm] = useState({ file: null, store: "", address: "" });
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([billingApi.me(), storeApi.mine(), addressApi.list()]).then(([b, s, a]) => {
      setBilling(b);
      const active = s.filter((x) => x.is_active);
      setStores(active);
      setAddresses(a);
      setForm((f) => ({ ...f, store: active[0]?.id || "", address: active.length ? "" : a[0]?.id || "" }));
    });
  }, []);

  const downloadTemplate = async () => {
    const blob = await importApi.template();
    const url = URL.createObjectURL(blob);
    const link = Object.assign(document.createElement("a"), { href: url, download: "plantilla-piezas-yonkeparts.csv" });
    link.click();
    URL.revokeObjectURL(url);
  };

  const send = async (isPreview) => {
    setBusy(true);
    try {
      const data = await importApi.upload({ ...form, preview: isPreview });
      if (isPreview) {
        setPreview(data);
        setResult(null);
      } else {
        setResult(data);
        setPreview(null);
        toast.success(`${data.created} pieza${data.created === 1 ? "" : "s"} publicada${data.created === 1 ? "" : "s"}.`, "complete");
      }
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!billing) return <Loader />;

  if (!billing.plan.can_bulk_import) {
    return (
      <EmptyState icon="fa-file-excel" title="Sube todo tu inventario de una vez" action={<Link to="/panel/plan" className="btn btn-accent">Ver planes</Link>}>
        La carga masiva desde Excel o CSV está incluida en los planes Pro y Yonke. Ideal si tienes cientos de piezas.
      </EmptyState>
    );
  }

  const report = preview || result;

  return (
    <div className="stack">
      <div>
        <h1>Carga masiva</h1>
        <p className="muted">Llena la plantilla en Excel, súbela y revisa la vista previa antes de publicar. Las fotos se agregan después desde «Mis piezas».</p>
      </div>

      <section className="card stack">
        <h2>1. Descarga la plantilla</h2>
        <p className="muted">Una fila por pieza. Puedes guardarla como .xlsx o .csv.</p>
        <button className="btn btn-dark align-start" onClick={downloadTemplate}>
          <i className="fa-solid fa-file-arrow-down" aria-hidden="true" /> Descargar plantilla
        </button>
        <details>
          <summary>Columnas de la plantilla</summary>
          <table className="table">
            <thead>
              <tr>
                <th>Columna</th>
                <th>Obligatoria</th>
                <th>Ejemplo</th>
              </tr>
            </thead>
            <tbody>
              {COLUMNS.map(([col, req, ex]) => (
                <tr key={col}>
                  <td><code>{col}</code></td>
                  <td>{req}</td>
                  <td className="muted">{ex}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>

      <section className="card stack">
        <h2>2. Sube tu archivo</h2>
        <div className="grid-2">
          <Field label="Publicar en" htmlFor="imp-store">
            <select id="imp-store" value={form.store} onChange={(e) => setForm({ ...form, store: e.target.value, address: "" })}>
              <option value="">A mi nombre</option>
              {stores.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </Field>
          {!form.store && (
            <Field label="Ubicación de las piezas" htmlFor="imp-addr">
              <select id="imp-addr" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })}>
                <option value="">Elige una dirección</option>
                {addresses.map((a) => (
                  <option key={a.id} value={a.id}>{a.label}</option>
                ))}
              </select>
            </Field>
          )}
        </div>
        <Field label="Archivo (.xlsx o .csv, máximo 500 filas)" htmlFor="imp-file">
          <input
            id="imp-file"
            type="file"
            accept=".csv,.xlsx"
            onChange={(e) => {
              setForm({ ...form, file: e.target.files[0] || null });
              setPreview(null);
              setResult(null);
            }}
          />
        </Field>
        <div className="row">
          <button className="btn btn-dark" disabled={!form.file || busy || (!form.store && !form.address)} onClick={() => send(true)}>
            {busy && !preview ? "Revisando…" : "Revisar archivo"}
          </button>
          {preview && preview.valid > 0 && (
            <button className="btn btn-accent" disabled={busy} onClick={() => send(false)}>
              {busy ? "Publicando…" : `Publicar ${preview.valid} pieza${preview.valid === 1 ? "" : "s"}`}
            </button>
          )}
        </div>
      </section>

      {report && (
        <section className="card stack" aria-live="polite">
          <h2>{result ? "Resultado" : "Vista previa"}</h2>
          <div className="stat-row">
            <div className="stat">
              <strong>{report.total}</strong>
              <span>filas leídas</span>
            </div>
            <div className="stat stat-money">
              <strong>{result ? result.created : preview.valid}</strong>
              <span>{result ? "publicadas" : "listas para publicar"}</span>
            </div>
            <div className={`stat ${report.errors.length ? "attention" : ""}`}>
              <strong>{report.errors.length}</strong>
              <span>con errores</span>
            </div>
          </div>
          {report.errors.length > 0 && (
            <table className="table">
              <thead>
                <tr>
                  <th className="num">Fila</th>
                  <th>Pieza</th>
                  <th>Qué corregir</th>
                </tr>
              </thead>
              <tbody>
                {report.errors.map((e) => (
                  <tr key={e.row}>
                    <td className="num">{e.row}</td>
                    <td>{e.title || <span className="muted">Sin título</span>}</td>
                    <td>{e.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {result && (
            <Link to="/panel/piezas" className="btn btn-dark">
              Ir a Mis piezas para agregar fotos
            </Link>
          )}
        </section>
      )}
    </div>
  );
}
