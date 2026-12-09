// Meadow colour shared by the grass blades and the ground under them, so a field reads as the same grass
// whether it is drawn as blades (near) or only as terrain colour (far, where the blades thin out).
// Needs uniforms uMid, uTipA, uTipB declared by the including shader.
export default /* glsl */`
// tufts: blades grow in clumps ~1m across; the ground uses the same field so distant mottling matches the blades
float grassClump(vec2 xz) { return vnoise(xz * 0.8 + 3.7) * 0.65 + vnoise(xz * 2.3 - 1.3) * 0.35; }
void grassTone(vec2 xz, out vec3 midc, out vec3 tip) {
  float pn = fbm(xz * 0.035), pn2 = vnoise(xz * 0.13 + 7.0), big = fbm(xz * 0.0075 + 13.0);
  tip = mix(uTipB, uTipA, smoothstep(0.35, 0.7, pn));
  tip = mix(tip, vec3(0.88, 0.8, 0.44), smoothstep(0.55, 0.72, big) * 0.5);       // sun-bleached drifts
  tip = mix(tip, vec3(0.55, 0.7, 0.4), smoothstep(0.45, 0.28, big) * 0.45);        // lusher hollows
  midc = mix(uMid * (0.86 + 0.28 * pn2), vec3(0.32, 0.5, 0.3), smoothstep(0.45, 0.28, big) * 0.55);
  // a lawn is never one green (TotK's Hateno: soft shapes some tens of metres across): sun-dried patches lean
  // yellow, lush ones a deeper, cooler green
  float med = fbm(xz * 0.05 + 31.0), dry = smoothstep(0.54, 0.68, med), lush = smoothstep(0.47, 0.33, med);
  midc = mix(midc, midc * vec3(1.14, 1.05, 0.7), dry * 0.6); tip = mix(tip, tip * vec3(1.08, 1.02, 0.72), dry * 0.6);
  midc = mix(midc, midc * vec3(0.76, 0.9, 0.86), lush * 0.6); tip = mix(tip, tip * vec3(0.8, 0.92, 0.88), lush * 0.5);
  // under a low orange sun a meadow still reads green (refs/ruins.png): the more coloured the sunlight, the more of
  // its tint is taken back out of the grass
  float warm = (max(uSunColor.r, max(uSunColor.g, uSunColor.b)) - min(uSunColor.r, min(uSunColor.g, uSunColor.b))) / max(uSunColor.r, 0.05);
  vec3 keep = mix(vec3(1.0), vec3(dot(uSunColor, vec3(0.333))) / max(uSunColor, vec3(0.05)), 0.45 * smoothstep(0.2, 0.5, warm));
  keep.b = min(keep.b, 1.08);                     // the red goes down; blue is not pushed up, or shaded grass turns teal
  midc *= keep; tip *= keep;
}
`;
