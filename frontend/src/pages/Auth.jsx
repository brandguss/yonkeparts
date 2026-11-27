import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { errorMessage, fieldErrors } from "../api/client";
import { Field, PasswordInput, PasswordStrength } from "../components/common";
import GoogleButton from "../components/GoogleButton";
import { Logo } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

function AuthShell({ title, subtitle, children }) {
  return (
    <div className="auth-page">
      <div className="auth-card">
        <Logo />
        <h1>{title}</h1>
        <p className="muted">{subtitle}</p>
        {children}
      </div>
    </div>
  );
}

export function Login() {
  const { user, login } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from || "/";
  const [form, setForm] = useState({ login: "", password: "" });
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  if (user) return <Navigate to={redirectTo} replace />;

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setSending(true);
    try {
      const u = await login(form.login.trim(), form.password);
      toast.success(`Bienvenido, ${u.first_name || u.username}.`);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSending(false);
    }
  };

  return (
    <AuthShell title="Inicia sesión" subtitle="Compra, vende y da seguimiento a tus pedidos.">
      <form onSubmit={submit} className="stack" noValidate>
        <Field label="Usuario o correo" htmlFor="login">
          <input id="login" autoComplete="username" value={form.login} onChange={(e) => setForm({ ...form, login: e.target.value })} required />
        </Field>
        <Field label="Contraseña" htmlFor="password">
          <PasswordInput id="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
        </Field>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="btn btn-dark btn-block" disabled={sending || !form.login || !form.password}>
          {sending ? "Entrando…" : "Iniciar sesión"}
        </button>
      </form>
      <small className="muted center">
        Al iniciar sesión sigues sujeto a los <Link to="/terminos">Términos</Link> y al{" "}
        <Link to="/privacidad">Aviso de Privacidad</Link>.
      </small>
      <div className="divider">
        <span>o</span>
      </div>
      <GoogleButton redirectTo={redirectTo} />
      <p className="auth-switch">
        ¿No tienes cuenta? <Link to="/registro" state={location.state}>Crea una</Link>
      </p>
    </AuthShell>
  );
}

export function Register() {
  const { user, register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({
    username: "",
    email: "",
    first_name: "",
    password: "",
    password2: "",
    accept_terms: false,
    marketing_opt_in: false,
  });
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const mismatch = form.password2 && form.password !== form.password2;

  const submit = async (e) => {
    e.preventDefault();
    setErrors({});
    setSending(true);
    try {
      await register(form);
      toast.success("Cuenta creada. ¡Bienvenido a YonkeParts!");
      navigate(location.state?.from || "/", { replace: true });
    } catch (err) {
      const fe = fieldErrors(err);
      setErrors(Object.keys(fe).length ? fe : { detail: errorMessage(err) });
    } finally {
      setSending(false);
    }
  };

  return (
    <AuthShell title="Crea tu cuenta" subtitle="Con una cuenta puedes comprar y también vender tus piezas.">
      <form onSubmit={submit} className="stack" noValidate>
        <Field label="Nombre de usuario" htmlFor="username" error={errors.username} hint="Será tu nombre público. Letras, números, punto o guion bajo.">
          <input id="username" autoComplete="username" value={form.username} onChange={set("username")} maxLength={30} required />
        </Field>
        <Field label="Correo electrónico" htmlFor="email" error={errors.email}>
          <input id="email" type="email" autoComplete="email" value={form.email} onChange={set("email")} required />
        </Field>
        <Field label="Tu nombre" htmlFor="first_name" optional error={errors.first_name}>
          <input id="first_name" autoComplete="given-name" value={form.first_name} onChange={set("first_name")} />
        </Field>
        <Field label="Contraseña" htmlFor="password" error={errors.password} hint="Mínimo 8 caracteres. Evita contraseñas comunes o solo números.">
          <PasswordInput id="password" autoComplete="new-password" value={form.password} onChange={set("password")} required />
          <PasswordStrength password={form.password} />
        </Field>
        <Field label="Confirma tu contraseña" htmlFor="password2" error={errors.password2 || (mismatch ? "Las contraseñas no coinciden." : "")}>
          <PasswordInput id="password2" autoComplete="new-password" value={form.password2} onChange={set("password2")} required />
        </Field>
        <div className="consents">
          {/* Consentimiento expreso: nunca premarcado */}
          <label className={`check consent-check ${errors.accept_terms ? "has-error" : ""}`}>
            <input
              type="checkbox"
              checked={form.accept_terms}
              onChange={(e) => setForm({ ...form, accept_terms: e.target.checked })}
              required
            />
            <span>
              He leído y acepto los{" "}
              <Link to="/terminos" target="_blank" rel="noreferrer">
                Términos y Condiciones
              </Link>{" "}
              y el{" "}
              <Link to="/privacidad" target="_blank" rel="noreferrer">
                Aviso de Privacidad
              </Link>
              , y doy mi consentimiento para el tratamiento de mis datos personales, incluidos los patrimoniales y
              financieros necesarios para comprar y vender.
            </span>
          </label>
          {errors.accept_terms && <small className="error-text">{errors.accept_terms}</small>}
          <label className="check consent-check">
            <input
              type="checkbox"
              checked={form.marketing_opt_in}
              onChange={(e) => setForm({ ...form, marketing_opt_in: e.target.checked })}
            />
            <span>
              Quiero recibir ofertas y novedades de YonkeParts <span className="muted">(opcional, puedes cambiarlo cuando quieras)</span>.
            </span>
          </label>
        </div>
        {errors.detail && <p className="form-error">{errors.detail}</p>}
        <button className="btn btn-dark btn-block" disabled={sending || mismatch || !form.accept_terms}>
          {sending ? "Creando cuenta…" : "Crear cuenta"}
        </button>
      </form>
      <div className="divider">
        <span>o</span>
      </div>
      <GoogleButton />
      <small className="muted center">
        Si entras con Google por primera vez, te pediremos aceptar los Términos y el Aviso de Privacidad.
      </small>
      <p className="auth-switch">
        ¿Ya tienes cuenta? <Link to="/login">Inicia sesión</Link>
      </p>
    </AuthShell>
  );
}
