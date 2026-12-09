// 对照场景：初始台地的遗迹（refs/sources.json → ruins）。
// 构图对着原作截图：日落逆光，近景是开满白花的草地，左边一棵逆光的大树，右边残墙、石柱和台阶，
// 远处是雾中的台地。看逆光下的透光、暖色雾和遗迹的石材。
defineScene((m) => {
  m.name('对照 · 遗迹日落');
  const t = m.terrain;

  t.noise({ amp: 2.5, scale: 0.03, octaves: 3, seed: 1 });
  t.flatten(10, -20, { radius: 40, height: 1, falloff: 30 });
  t.hill(-260, -420, { radius: 90, height: -60, shape: 'smooth', seed: 2 });
  t.mountains({ inner: 420, outer: 900, height: 110, base: -30, scale: 0.0035, warp: 100, seed: 3, ridges: 0.2 });
  t.plateau(-420, -760, { radius: 140, height: 120, cliff: 25, ledges: 2, warp: 40, seed: 4 });
  t.plateau(-150, -880, { radius: 110, height: 150, cliff: 25, ledges: 2, warp: 40, seed: 5 });

  // 残墙、石柱、残拱：离镜头 18–28m，占满画面右半边（原作里墙顶到画面上沿）
  m.place('ruin.wall', 15, -20, { rotation: 0.12, variant: 1, scale: 2.0 });
  m.place('ruin.wall', 8, -25, { rotation: -0.05, variant: 0, scale: 1.7 });
  m.place('ruin.wall', 24, -14, { rotation: -0.7, variant: 2, scale: 2.0 });
  m.place('ruin.pillar', 4.5, -19, { scale: 2.0, variant: 1 });
  m.place('ruin.pillar', 9, -15, { scale: 1.6, variant: 2 });
  m.place('ruin.pillar', 22, -22, { scale: 2.3, variant: 0 });
  m.place('ruin.arch', 20, -32, { rotation: 0.2, scale: 2.0 });
  m.place('ruin.pillar', -14, -12, { scale: 2.4, variant: 2, rotation: 2.4 });                              // 左边靠近镜头的残柱
  m.place('ruin.wall', -20, -34, { rotation: 0.5, variant: 0, scale: 1.5 });

  m.place('tree.big', -7.5, -33, { scale: 0.9, variant: 1, rotation: 1.2 });              // 逆光大树：影子落在中景，不盖住镜头前的花
  m.scatter('flower.umbel', { count: 1100, area: m.circle(0, -10, 28), rules: { noise: { scale: 0.11, threshold: 0.5, seed: 2 } }, seed: 6 });
  m.scatter('flower.umbel', { count: 300, area: m.circle(3, 0, 8), rules: { noise: { scale: 0.3, threshold: 0.42, seed: 5 } }, seed: 8 });                               // 镜头前的一片
  m.scatter('plant.broadleaf', { count: 40, area: m.circle(0, -4, 10), seed: 7 });

  m.grass({ center: [0, -20], radius: 170, height: 1.0 });
  m.env({ time: 0.9, sunTurn: -55, wind: 0.3, fogDensity: 0.0018, haze: '#e8d3a6', hazeFar: 0.45, clouds: 0.45, snowLine: 400, glare: 0.9 });
  m.camera('ref', { label: '对照机位', at: [2, 6], eye: 1.1, look: [6, -30], lookEye: 2.5, fov: 52 });
});
