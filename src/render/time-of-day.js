// Time of day: interpolates sun direction/color, sky, fog and ambient between dawn, noon and dusk keys.
// Low sun stays golden rather than orange, with enough sky fill that greens stay green at dusk (as in BotW).
import * as THREE from 'three';
import { U } from './uniforms.js';
import { HZ_DIRS } from './horizon.js';

const KEYS = [
  { elev: 0.14, az: -1.5, sun: [1.0, 0.74, 0.5], si: 1.3, zen: '#6a87c2', fog: '#efcfae', sky: [0.38, 0.40, 0.52], gnd: [0.25, 0.22, 0.18], fd: 0.0034 },
  { elev: 0.95, az: -0.55, sun: [1.0, 0.95, 0.84], si: 1.26, zen: '#3f86d6', fog: '#cfe6f2', sky: [0.39, 0.45, 0.6], gnd: [0.28, 0.3, 0.2], fd: 0.0026 },
  { elev: 0.21, az: 0.55, sun: [1.0, 0.7, 0.45], si: 1.38, zen: '#5a86a8', fog: '#e9b78f', sky: [0.31, 0.33, 0.42], gnd: [0.21, 0.2, 0.16], fd: 0.0028 },
  // blue hour after sunset: the sun is below the horizon, a faint cool moonlight from the other side
  { elev: 0.32, az: 2.6, sun: [0.55, 0.64, 0.95], si: 0.22, zen: '#16233f', fog: '#3a4566', sky: [0.15, 0.18, 0.28], gnd: [0.07, 0.07, 0.09], fd: 0.003 }
];

// fogOverride: m.env({ fogDensity }) or null; fogBase: the density the frame loop applies;
// haze: m.env({ haze }) colour blended into the time-of-day fog/horizon colour, or null
// zenith: m.env({ zenith }) colour blended into the time-of-day sky colour overhead the same way, or null
// sunTurn: m.env({ sunTurn }) in radians, the sun's whole path turned about the vertical (which side of the scene is lit)
export const atmosphere = { fogOverride: null, fogBase: 0.0034, haze: null, zenith: null, sunTurn: 0 };
const HAZE_MIX = 0.6;

const _ca = new THREE.Color(), _cb = new THREE.Color();
const lerpA = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

// pick the two horizon-map azimuths around the sun and the sun's elevation tangent
function updateSunHorizon() {
  const sd = U.uSunDir.value, hl = Math.hypot(sd.x, sd.z) || 1e-4;
  U.uSunTan.value = sd.y / hl;
  let a = Math.atan2(sd.z, sd.x); if (a < 0) a += Math.PI * 2;
  const f = a / (Math.PI * 2) * HZ_DIRS, i0 = Math.floor(f) % HZ_DIRS, i1 = (i0 + 1) % HZ_DIRS, keys = ['x', 'y', 'z', 'w'];
  const set = (vA, vB, i) => { vA.set(0, 0, 0, 0); vB.set(0, 0, 0, 0); (i < 4 ? vA : vB)[keys[i & 3]] = 1; };
  set(U.uMA0.value, U.uMA1.value, i0); set(U.uMB0.value, U.uMB1.value, i1); U.uHzW.value = f - Math.floor(f);
}

// v: 0 dawn · 0.5 noon · 1 dusk · 1.25 night
export function applyTOD(v) {
  v = Math.max(0, Math.min(1.25, v));
  const seg = v < 0.5 ? 0 : v < 1 ? 1 : 2, t = seg < 2 ? (v - seg * 0.5) / 0.5 : (v - 1) / 0.25, s = t * t * (3 - 2 * t), A = KEYS[seg], B = KEYS[seg + 1];
  const elev = A.elev + (B.elev - A.elev) * s, az = A.az + (B.az - A.az) * s + atmosphere.sunTurn;
  U.uSunDir.value.set(Math.cos(elev) * Math.sin(az), Math.sin(elev), -Math.cos(elev) * Math.cos(az)).normalize();
  const sc = lerpA(A.sun, B.sun, s), si = A.si + (B.si - A.si) * s; U.uSunColor.value.setRGB(sc[0] * si, sc[1] * si, sc[2] * si);
  U.uZenith.value.copy(_ca.set(A.zen)).lerp(_cb.set(B.zen), s); U.uFogColor.value.copy(_ca.set(A.fog)).lerp(_cb.set(B.fog), s);
  const hz = HAZE_MIX * Math.max(0, 1 - 0.6 * Math.abs(v - 0.5) * 2) * (v > 1 ? 1 - (v - 1) * 4 : 1);  // strongest at noon, keeps dawn/dusk warmth
  if (atmosphere.haze) U.uFogColor.value.lerp(atmosphere.haze, hz);
  if (atmosphere.zenith) U.uZenith.value.lerp(atmosphere.zenith, hz);
  U.uNight.value = v <= 0.95 ? 0 : Math.min(1, (v - 0.95) / 0.2);   // windows, lanterns and stars come on as the sun reaches the horizon, not while it is still up
  const sk = lerpA(A.sky, B.sky, s), gn = lerpA(A.gnd, B.gnd, s); U.uSkyAmb.value.setRGB(...sk); U.uGroundAmb.value.setRGB(...gn);
  atmosphere.fogBase = atmosphere.fogOverride != null ? atmosphere.fogOverride : A.fd + (B.fd - A.fd) * s; U.uFogDensity.value = atmosphere.fogBase;
  updateSunHorizon();
}

export const todLabel = v => v < 0.12 ? '清晨' : v < 0.4 ? '上午' : v < 0.6 ? '正午' : v < 0.85 ? '午后' : v < 1.05 ? '黄昏' : '入夜';
