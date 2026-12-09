// Build the Blender-made models: runs every tools/blender/<pack>.py through headless Blender, each writing
// assets/<pack>.glb (then re-packed with quantized attributes, tools/glb-pack.mjs), then lists the packs in assets/index.json (what the page loads and tools/build.mjs inlines).
//
//   node tools/assets.mjs [pack ...] [--preview dir] [--blender /path/to/blender]
//
// With no pack named, all of them are rebuilt. --preview also renders contact sheets (<dir>/<pack>_*.png) to look
// at the shapes. Needs Blender 4.2 or newer on PATH (or --blender); the .glb files are committed, so the engine
// and the page builder do not need Blender.
import { readdirSync, readFileSync, writeFileSync, mkdirSync, existsSync, statSync } from 'node:fs';
import { dirname, resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { spawnSync } from 'node:child_process';
import { packGLB } from './glb-pack.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const { values: opt, positionals } = parseArgs({ allowPositionals: true, options: { preview: { type: 'string' }, blender: { type: 'string', default: 'blender' } } });
const dir = join(ROOT, 'tools/blender'), out = join(ROOT, 'assets');
const all = readdirSync(dir).filter(f => f.endsWith('.py') && f !== 'lib.py').map(f => f.slice(0, -3)).sort();
const packs = positionals.length ? positionals : all;
mkdirSync(out, { recursive: true });
if (opt.preview) mkdirSync(resolve(opt.preview), { recursive: true });
for (const p of packs) {
  if (!all.includes(p)) { console.error(`no such pack: ${p} (have ${all.join(', ')})`); process.exit(1); }
  const args = ['-b', '--factory-startup', '-P', join(dir, p + '.py'), '--', join(out, p + '.glb')];
  if (opt.preview) args.push(join(resolve(opt.preview), p + '.png'));
  const t0 = Date.now(), r = spawnSync(opt.blender, args, { encoding: 'utf8', maxBuffer: 1 << 28 });
  if (r.error) { console.error(`could not run Blender (${opt.blender}): ${r.error.message}`); process.exit(1); }
  const log = (r.stdout || '') + (r.stderr || ''), err = /Traceback|Error: /.test(log) || r.status !== 0 || !existsSync(join(out, p + '.glb'));
  const line = (log.match(/^exported .*$/m) || [''])[0];
  console.log(`${p}: ${err ? 'FAILED' : line || 'ok'} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
  if (err) { console.error(log.split('\n').filter(l => !/^EGL|^Fra:|INFO/.test(l)).slice(-30).join('\n')); process.exit(1); }
  // Blender writes floats throughout; re-pack quantized (tools/glb-pack.mjs)
  const raw = readFileSync(join(out, p + '.glb')), packed = packGLB(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
  writeFileSync(join(out, p + '.glb'), packed);
  console.log(`  packed ${(raw.length / 1024).toFixed(0)}KB → ${(packed.length / 1024).toFixed(0)}KB`);
}
const files = all.map(p => p + '.glb').filter(f => existsSync(join(out, f)));
writeFileSync(join(out, 'index.json'), JSON.stringify({ files }, null, 1) + '\n');
console.log('assets/index.json:', files.map(f => `${f} ${(statSync(join(out, f)).size / 1024).toFixed(0)}KB`).join(', '));
