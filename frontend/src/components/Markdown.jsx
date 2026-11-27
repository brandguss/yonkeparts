/**
 * Renderizador de Markdown mínimo y seguro (sin HTML crudo) para los documentos legales.
 * Soporta: # ## ###, párrafos, listas - y 1., tablas |a|b|, **negritas**, `código` y [enlaces](/ruta).
 */
import { Link } from "react-router-dom";

export const slugify = (text) =>
  text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/(^-|-$)/g, "");

/** Convierte el texto de una línea en nodos React (negritas, código y enlaces). */
function inline(text, keyBase = "") {
  const parts = [];
  const regex = /(\*\*([^*]+)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)|«([^»]+)»)/g;
  let last = 0;
  let match;
  let i = 0;
  while ((match = regex.exec(text))) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    const key = `${keyBase}-${i++}`;
    if (match[2]) parts.push(<strong key={key}>{inline(match[2], key)}</strong>);
    else if (match[3]) parts.push(<code key={key}>{match[3]}</code>);
    else if (match[4]) {
      const href = match[5];
      parts.push(
        href.startsWith("/") ? (
          <Link key={key} to={href}>
            {match[4]}
          </Link>
        ) : (
          <a key={key} href={href} target="_blank" rel="noreferrer">
            {match[4]}
          </a>
        )
      );
    } else if (match[6]) parts.push(`«${match[6]}»`);
    last = regex.lastIndex;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

/** Divide el documento en bloques y devuelve también los encabezados para el índice. */
export function parseMarkdown(source) {
  const lines = source.replace(/\r/g, "").split("\n");
  const blocks = [];
  const headings = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    const h = line.match(/^(#{1,3})\s+(.*)$/);
    if (h) {
      const level = h[1].length;
      const id = slugify(h[2]);
      blocks.push({ type: "h", level, text: h[2], id });
      if (level === 2) headings.push({ id, text: h[2] });
      i++;
      continue;
    }
    if (/^\|/.test(line)) {
      const rows = [];
      while (i < lines.length && /^\|/.test(lines[i])) {
        if (!/^\|[\s:|-]+\|$/.test(lines[i])) rows.push(lines[i].split("|").slice(1, -1).map((c) => c.trim()));
        i++;
      }
      blocks.push({ type: "table", rows });
      continue;
    }
    if (/^(-|\d+\.)\s+/.test(line)) {
      const ordered = /^\d+\./.test(line);
      const items = [];
      while (i < lines.length && /^(-|\d+\.)\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^(-|\d+\.)\s+/, ""));
        i++;
      }
      blocks.push({ type: ordered ? "ol" : "ul", items });
      continue;
    }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,3}\s|\||-\s|\d+\.\s)/.test(lines[i])) {
      para.push(lines[i].trim());
      i++;
    }
    blocks.push({ type: "p", text: para.join(" ") });
  }
  return { blocks, headings };
}

export default function Markdown({ blocks }) {
  return (
    <div className="markdown">
      {blocks.map((b, idx) => {
        const key = `b${idx}`;
        if (b.type === "h") {
          const Tag = `h${Math.max(b.level, 2)}`; // El título (#) lo muestra la página; ## = h2, ### = h3
          return (
            <Tag key={key} id={b.id}>
              {inline(b.text, key)}
            </Tag>
          );
        }
        if (b.type === "ul" || b.type === "ol") {
          const Tag = b.type;
          return (
            <Tag key={key}>
              {b.items.map((item, j) => (
                <li key={j}>{inline(item, `${key}-${j}`)}</li>
              ))}
            </Tag>
          );
        }
        if (b.type === "table") {
          const [head, ...rows] = b.rows;
          return (
            <div key={key} className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    {head.map((c, j) => (
                      <th key={j}>{inline(c, `${key}-h${j}`)}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, j) => (
                    <tr key={j}>
                      {r.map((c, k) => (
                        <td key={k}>{inline(c, `${key}-${j}-${k}`)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }
        return <p key={key}>{inline(b.text, key)}</p>;
      })}
    </div>
  );
}
