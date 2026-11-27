import { orderApi } from "../../api/services";
import { OrderList } from "../MyOrders";

export default function Sales() {
  return (
    <div className="stack">
      <h1>Mis ventas</h1>
      <p className="muted">
        Cuando te paguen, alista la pieza y márcala como lista. El comprador recibirá su código QR; escanéalo al
        entregar para cerrar la venta.
      </p>
      <OrderList
        fetcher={orderApi.sales}
        linkTo={(o) => `/panel/ventas/${o.code}`}
        emptyTitle="Aún no tienes ventas"
        emptyText="Cuando alguien compre una de tus piezas, aparecerá aquí."
        showBuyer
      />
    </div>
  );
}
