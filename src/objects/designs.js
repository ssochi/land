// House designs made in Blender (tools/blender/buildings.py → assets/buildings.glb): what the village layout needs
// to know about each, read from the model's custom properties. A design record has the fields the layout reads from
// a generated house's parameters (width, depth, doorA, lot …), so both kinds of house go through the same code.
import { assetGeo, assetVariants } from './assets.js';

// [] until the buildings pack is loaded (then the village and m.building fall back to generated houses)
export function houseDesigns() {
  const n = assetVariants('house'), out = [];
  for (let v = 0; v < n; v++) {
    const u = assetGeo('house', v, 0).userData;
    if (!u.width || !u.foot) continue;
    // the ground a design needs: its footprint rectangles grown a little, as one box
    let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
    for (const [cx, cz, w, d] of u.foot) { x0 = Math.min(x0, cx - w / 2 - 0.65); x1 = Math.max(x1, cx + w / 2 + 0.65); z0 = Math.min(z0, cz - d / 2 - 0.65); z1 = Math.max(z1, cz + d / 2 + 0.65); }
    out.push({ design: v, style: 'hateno', front: 'eave', width: u.width, depth: u.depth, floors: u.floors || 1, roof: 'tile', doorA: u.doorA || 0,
      tower: u.tower ? 1 : 0, towerSide: u.towerSide || 0, towerShape: 'square', chimney: u.chimSide ? 'tall' : false, chimSide: u.chimSide || 0, porch: false,
      foot: u.foot, door: [u.doorA || 0, u.depth / 2 + 1.3], lot: [+(x1 - x0).toFixed(2), +(z1 - z0).toFixed(2)], lotC: [+((x0 + x1) / 2).toFixed(2), +((z0 + z1) / 2).toFixed(2)],
      landmark: v < 2, base: 2.2, lift: 0, steps: 0 });
  }
  return out;
}
