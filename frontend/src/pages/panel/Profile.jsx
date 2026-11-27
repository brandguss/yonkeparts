import { useState } from "react";
import { errorMessage, fieldErrors } from "../../api/client";
import { authApi } from "../../api/services";
import { Field, PasswordInput, PasswordStrength, VerifiedBadge } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { ROLE_LABELS } from "../../utils/format";

export default function Profile() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({ first_name: user.first_name, last_name: user.last_name, phone: user.phone, avatar: null });
  const [pwd, setPwd] = useState({ current_password: "", new_password: "", new_password2: "" });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  const saveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = { ...form };
      if (!payload.avatar) delete payload.avatar;
      setUser(await authApi.updateMe(payload));
      toast.success("Perfil actualizado.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const savePassword = async (e) => {
    e.preventDefault();
    setErrors({});
    try {
      await authApi.changePassword(pwd);
      toast.success("Contraseña actualizada.");
      setPwd({ current_password: "", new_password: "", new_password2: "" });
    } catch (err) {
      setErrors(fieldErrors(err));
    }
  };

  return (
    <div className="stack">
      <h1>Mi perfil</h1>
      <div className="card">
        <p>
          <strong>@{user.username}</strong> · {user.email} · {ROLE_LABELS[user.role]} {user.is_verified && <VerifiedBadge />}
        </p>
        <form onSubmit={saveProfile} className="stack">
          <div className="grid-2">
            <Field label="Nombre" htmlFor="fn">
              <input id="fn" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
            </Field>
            <Field label="Apellidos" htmlFor="ln">
              <input id="ln" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
            </Field>
            <Field label="Teléfono" htmlFor="ph" hint="Se comparte con tus compradores cuando pagan.">
              <input id="ph" inputMode="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </Field>
            <Field label="Foto de perfil" htmlFor="av">
              <input id="av" type="file" accept="image/*" onChange={(e) => setForm({ ...form, avatar: e.target.files[0] })} />
            </Field>
          </div>
          <button className="btn btn-dark" disabled={saving}>
            {saving ? "Guardando…" : "Guardar perfil"}
          </button>
        </form>
      </div>

      <div className="card">
        <h2>{user.has_password ? "Cambiar contraseña" : "Crear contraseña"}</h2>
        <form onSubmit={savePassword} className="stack">
          {user.has_password && (
            <Field label="Contraseña actual" htmlFor="cp" error={errors.current_password}>
              <PasswordInput id="cp" value={pwd.current_password} onChange={(e) => setPwd({ ...pwd, current_password: e.target.value })} />
            </Field>
          )}
          <Field label="Nueva contraseña" htmlFor="np" error={errors.new_password}>
            <PasswordInput id="np" autoComplete="new-password" value={pwd.new_password} onChange={(e) => setPwd({ ...pwd, new_password: e.target.value })} />
            <PasswordStrength password={pwd.new_password} />
          </Field>
          <Field label="Confirma la nueva contraseña" htmlFor="np2" error={errors.new_password2}>
            <PasswordInput id="np2" autoComplete="new-password" value={pwd.new_password2} onChange={(e) => setPwd({ ...pwd, new_password2: e.target.value })} />
          </Field>
          <button className="btn btn-dark">Actualizar contraseña</button>
        </form>
      </div>
    </div>
  );
}
