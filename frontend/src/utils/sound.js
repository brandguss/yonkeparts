/**
 * Sonidos de la interfaz generados con Web Audio API (sin archivos de audio).
 *
 * Uso:  import { playSound } from "../utils/sound";
 *       playSound("success");
 *
 * Sonidos: success · error · cart · payment · complete · notify · take
 * Preferencia por dispositivo en localStorage ("yp_sound": "on" | "off"). Activado por defecto.
 */

const STORAGE_KEY = "yp_sound";
const VOLUME = 0.18; // Volumen general: discreto, no debe asustar a nadie en el mostrador

let ctx = null;
let lastPlay = { name: "", at: 0 };

/** Lee la preferencia; si el navegador no permite localStorage, quedan activados. */
export function soundEnabled() {
  try {
    return localStorage.getItem(STORAGE_KEY) !== "off";
  } catch {
    return true;
  }
}

export function setSoundEnabled(on) {
  try {
    localStorage.setItem(STORAGE_KEY, on ? "on" : "off");
  } catch {
    /* Navegador sin almacenamiento: se ignora */
  }
  if (on) playSound("success");
}

function audio() {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  if (!ctx) ctx = new AudioCtx();
  // Los navegadores suspenden el audio hasta que la persona interactúa con la página
  if (ctx.state === "suspended") ctx.resume().catch(() => {});
  return ctx;
}

/**
 * Una nota con envolvente suave (ataque corto y caída exponencial).
 * @param {AudioContext} ac
 * @param {number} freq   frecuencia en Hz
 * @param {number} start  segundos desde ahora
 * @param {number} length duración en segundos
 * @param {object} opts   type (onda), gain (0–1), slideTo (Hz final, opcional)
 */
function tone(ac, freq, start, length, { type = "sine", gain = 1, slideTo } = {}) {
  const t0 = ac.currentTime + start;
  const osc = ac.createOscillator();
  const env = ac.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t0);
  if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, t0 + length);
  env.gain.setValueAtTime(0.0001, t0);
  env.gain.exponentialRampToValueAtTime(VOLUME * gain, t0 + 0.012);
  env.gain.exponentialRampToValueAtTime(0.0001, t0 + length);
  osc.connect(env).connect(ac.destination);
  osc.start(t0);
  osc.stop(t0 + length + 0.05);
}

// Notas (Hz) para que los sonidos suenen afinados entre sí
const N = { G4: 392, A4: 440, C5: 523.25, E5: 659.25, G5: 783.99, A5: 880, C6: 1046.5, E6: 1318.5 };

const SOUNDS = {
  // Acción guardada: dos notas ascendentes
  success: (ac) => {
    tone(ac, N.E5, 0, 0.18, { gain: 0.8 });
    tone(ac, N.A5, 0.08, 0.28, { gain: 0.7 });
  },
  // Algo salió mal: dos notas graves, sin ser alarma
  error: (ac) => {
    tone(ac, 220, 0, 0.16, { type: "triangle", gain: 0.9 });
    tone(ac, 174.6, 0.13, 0.26, { type: "triangle", gain: 0.9 });
  },
  // Pieza al carrito: "pop" corto que sube
  cart: (ac) => {
    tone(ac, 420, 0, 0.12, { type: "triangle", gain: 0.9, slideTo: 880 });
    tone(ac, N.C6, 0.09, 0.14, { gain: 0.5 });
  },
  // Pago aprobado: arpegio de celebración con brillo final
  payment: (ac) => {
    [N.C5, N.E5, N.G5, N.C6].forEach((f, i) => tone(ac, f, i * 0.08, 0.35, { gain: 0.75 }));
    tone(ac, N.E6, 0.34, 0.6, { type: "triangle", gain: 0.35 });
  },
  // Pedido entregado / trabajo terminado: acorde resuelto
  complete: (ac) => {
    tone(ac, N.G4, 0, 0.5, { gain: 0.5 });
    tone(ac, N.C5, 0.06, 0.55, { gain: 0.6 });
    tone(ac, N.E5, 0.12, 0.6, { gain: 0.6 });
    tone(ac, N.C6, 0.2, 0.7, { type: "triangle", gain: 0.35 });
  },
  // Notificación nueva: campanita con armónico
  notify: (ac) => {
    tone(ac, N.A5, 0, 0.5, { gain: 0.6 });
    tone(ac, N.A5 * 2.76, 0, 0.25, { gain: 0.15 }); // brillo metálico
    tone(ac, N.E6, 0.14, 0.5, { gain: 0.35 });
  },
  // Tomar un pedido: click firme
  take: (ac) => {
    tone(ac, N.G5, 0, 0.09, { type: "square", gain: 0.25 });
    tone(ac, N.C6, 0.06, 0.16, { gain: 0.6 });
  },
};

/** Reproduce un sonido si están activados. Nunca lanza errores. */
export function playSound(name) {
  if (!soundEnabled() || !SOUNDS[name]) return;
  // Evita que dos avisos iguales se encimen (por ejemplo, doble clic)
  const now = Date.now();
  if (lastPlay.name === name && now - lastPlay.at < 250) return;
  lastPlay = { name, at: now };
  try {
    const ac = audio();
    if (ac) SOUNDS[name](ac);
  } catch {
    /* Sin audio disponible: la interfaz sigue igual */
  }
}

/**
 * Los navegadores no dejan sonar audio hasta que la persona toca la página.
 * Se llama una vez al iniciar: con el primer clic o tecla se prepara el audio, así los avisos
 * que llegan después (una venta, un pago aprobado) sí suenan.
 */
export function unlockAudioOnFirstGesture() {
  const unlock = () => {
    try {
      audio();
    } catch {
      /* sin audio */
    }
    window.removeEventListener("pointerdown", unlock);
    window.removeEventListener("keydown", unlock);
  };
  window.addEventListener("pointerdown", unlock);
  window.addEventListener("keydown", unlock);
}
