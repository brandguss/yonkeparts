import { useEffect, useState } from "react";
import { catalogApi } from "../api/services";

let cache = null;

/** Categorías, marcas, estados, etc. Se pide una vez y se reutiliza en toda la app. */
export default function useMeta() {
  const [meta, setMeta] = useState(cache);
  useEffect(() => {
    if (cache) return;
    catalogApi.meta().then((data) => {
      cache = data;
      setMeta(data);
    });
  }, []);
  return meta;
}
