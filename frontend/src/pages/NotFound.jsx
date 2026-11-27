import { Link } from "react-router-dom";
import { EmptyState } from "../components/common";

export default function NotFound() {
  return (
    <div className="container">
      <EmptyState icon="fa-car-burst" title="Esta página no existe" action={<Link to="/" className="btn btn-dark">Ir al inicio</Link>}>
        Puede que el enlace esté mal escrito o que la publicación ya se haya retirado.
      </EmptyState>
    </div>
  );
}
