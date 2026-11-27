import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage, fieldErrors } from "../../api/client";
import { authApi } from "../../api/services";
import { Field, PasswordInput, PasswordStrength, VerifiedBadge } from "../../components/common";
import { PlanBadge } from "../../components/social";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { ROLE_LABELS } from "../../utils/format";

/** Foto de perfil: vista previa inmediata, cambiar o quitar. */
function AvatarUploader() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [saving, setSaving] = useState(false);
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  const pick = (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    if (!f.type.startsWith("image/")) return toast.error("Elige una imagen (JPG, PNG o WEBP).");
    if (f.size > 5 * 1024 * 1024) return toast.error("La foto debe pesar máximo 5 MB.");
    setFile(f);
  };

  const save = async (avatar) => {
    setSaving(true);
    try {
      setUser(await authApi.updateMe({ avatar }));
      setFile(null);
      toast.success(avatar ? "Foto de perfil actualizada." : "Foto de perfil eliminada.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const shown = preview || user.avatar;

  return (
    <div className="avatar-uploader">
      <button type="button" className="avatar-circle" onClick={() => inputRef.current.click()} aria-label="Cambiar foto de perfil">
        {shown ? <img src={shown} alt="" /> : <span>{user.username[0].toUpperCase()}</span>}
        <span className="avatar-overlay">
          <i className="fa-solid fa-camera" aria-hidden="true" />
        </span>
      </button>
      <input ref={inputRef} type="file" accept="image/*" hidden onChange={pick} />
      <div className="stack-sm">
        <strong>Foto de perfil</strong>
        <small className="muted">Aparece en tus publicaciones, reseñas y en tu perfil público. JPG, PNG o WEBP de hasta 5 MB.</small>
        <div className="row">
          {file ? (
            <>
              <button type="button" className="btn btn-accent btn-sm" disabled={saving} onClick={() => save(file)}>
                {saving ? "Subiendo…" : "Guardar foto"}
              </button>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setFile(null)}>
                Cancelar
              </button>
            </>
          ) : (
            <>
              <button type="button" className="btn btn-dark btn-sm" onClick={() => inputRef.current.click()}>
                <i className="fa-solid fa-upload" aria-hidden="true" /> {user.avatar ? "Cambiar foto" : "Subir foto"}
              </button>
              {user.avatar && (
                <button type="button" className="btn btn-ghost btn-sm danger" disabled={saving} onClick={() => save("")}>
                  Quitar
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default function Profile() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({ first_name: user.first_name, last_name: user.last_name, phone: user.phone, whatsapp: user.whatsapp || "" });
  const [pwd, setPwd] = useState({ current_password: "", new_password: "", new_password2: "" });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const saveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      setUser(await authApi.updateMe(form));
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
      <div className="page-head">
        <h1>Mi perfil</h1>
        <Link to={`/vendedores/${user.username}`} className="btn btn-ghost btn-sm">
          <i className="fa-regular fa-eye" aria-hidden="true" /> Ver mi perfil público
        </Link>
      </div>
      <div className="card">
        <AvatarUploader />
        <p className="profile-line">
          <strong>@{user.username}</strong> <span className="muted">{user.email}</span> <span className="badge badge-muted">{ROLE_LABELS[user.role]}</span>
          {user.is_verified && <VerifiedBadge />}
          {user.plan?.has_badge && <PlanBadge name={user.plan.name} />}
        </p>
        <form onSubmit={saveProfile} className="stack">
          <div className="grid-2">
            <Field label="Nombre" htmlFor="fn">
              <input id="fn" value={form.first_name} onChange={set("first_name")} />
            </Field>
            <Field label="Apellidos" htmlFor="ln">
              <input id="ln" value={form.last_name} onChange={set("last_name")} />
            </Field>
            <Field label="Teléfono" htmlFor="ph" optional hint="Se comparte con tus compradores cuando pagan.">
              <input id="ph" inputMode="tel" value={form.phone} onChange={set("phone")} />
            </Field>
            <Field label="WhatsApp" htmlFor="wa" optional hint="10 dígitos. Si lo llenas, tus publicaciones muestran un botón para escribirte.">
              <input id="wa" inputMode="tel" placeholder="656 123 4567" value={form.whatsapp} onChange={set("whatsapp")} />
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
