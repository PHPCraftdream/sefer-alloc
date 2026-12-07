// P323 cross-run summary: per-host statistics and the cell board, derived from the committed per-run summary.csv (p323_reducer.py output).
// Usage: node p323_summary.mjs --dir <docs/perf/p323> [--md FILE] [--csv FILE] [--check DIR]
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); return i < 0 ? null : args[i + 1]; };
const dir = opt('--dir');
if (!dir) throw new Error('--dir required');
const rd = (f) => fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
const runs = JSON.parse(rd(path.join(dir, 'runs.json')));
const f3 = (x) => Number(x).toFixed(3);
const med = (a) => { const s = [...a].sort((x, y) => x - y); const n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };

const hosts = runs.map((r) => {
  const machine = rd(path.join(dir, r.dir, 'data/machine.txt'));
  const cpu = /^cpu: (.*?) \(\d+ logical cores\)$/m.exec(machine)?.[1];
  if (!cpu) throw new Error(`${r.dir}: no cpu line`);
  const lines = rd(path.join(dir, r.dir, 'summary.csv')).trim().split('\n');
  const head = lines[0].split(',');
  const rows = lines.slice(1).map((l) => { const f = l.split(','); return Object.fromEntries(head.map((h, i) => [h, f[i]])); });
  return { run: r.dir, ci: r.ci, cpu, rows };
});
const cells = hosts[0].rows.map((r) => r.cell);
for (const h of hosts) if (JSON.stringify(h.rows.map((r) => r.cell)) !== JSON.stringify(cells)) throw new Error('cell sets differ');

const out = [];
out.push('All figures are derived by `p323_summary.mjs` from the committed per-run `summary.csv` (reducer output); ratios are Sefer / mimalloc normalized time (xmalloc: ns per completed payload; cache cases: ns per written byte), 16 odd seeds, six paired repetitions per seed, seed-cluster bootstrap 95% interval; a cell is a LOSS iff the point is above 1.03 and the lower bound above 1 (`candidate` = 16 seeds and not a loss).', '');
out.push('Per host:', '');
out.push('| host | run | cells | LOSS | point above 1.03 | point above 1 | lowest point | median point | highest point (cell) |', '|---|---|---:|---:|---:|---:|---:|---:|---|');
for (const h of hosts) {
  const p = h.rows.map((r) => +r.point_sefer_mi);
  const hi = h.rows.reduce((a, b) => (+b.point_sefer_mi > +a.point_sefer_mi ? b : a));
  out.push(`| ${h.cpu} | ${h.run} | ${h.rows.length} | ${h.rows.filter((r) => r.decision === 'LOSS').length} | ${p.filter((x) => x > 1.03).length} | ${p.filter((x) => x > 1).length} | ${f3(Math.min(...p))} | ${f3(med(p))} | ${f3(Math.max(...p))} (${hi.cell}) |`);
}
out.push('', 'Per case (point of the ensemble, lowest / median / highest over the cells of the case):', '');
out.push(`| case | cells | ${hosts.map((h) => h.cpu).join(' | ')} |`, `|---|---:|${hosts.map(() => '---').join('|')}|`);
for (const c of ['xmalloc', 'cache-scratch', 'cache-thrash']) {
  const sel = (h) => h.rows.filter((r) => r.case === c).map((r) => +r.point_sefer_mi);
  out.push(`| ${c} | ${sel(hosts[0]).length} | ${hosts.map((h) => `${f3(Math.min(...sel(h)))} / ${f3(med(sel(h)))} / ${f3(Math.max(...sel(h)))}`).join(' | ')} |`);
}
out.push('', 'Cells (point and bootstrap 95% interval of `sefer` / `mi`):', '');
out.push(`| cell | ${hosts.map((h) => `${h.cpu} (${h.run})`).join(' | ')} |`, `|---|${hosts.map(() => '---').join('|')}|`);
for (let i = 0; i < cells.length; i++) out.push(`| ${cells[i]} | ${hosts.map((h) => `${f3(h.rows[i].point_sefer_mi)} [${f3(h.rows[i].boot_ci_lo)}; ${f3(h.rows[i].boot_ci_hi)}]`).join(' | ')} |`);
const md = out.join('\n') + '\n';

const csv = ['host,run,ci,cell,case,point,ci_lo,ci_hi,decision,seeds_gt103,sefer_sys,mi_sys'];
for (const h of hosts) for (const r of h.rows) csv.push([`"${h.cpu}"`, h.run, h.ci, r.cell, r.case, r.point_sefer_mi, r.boot_ci_lo, r.boot_ci_hi, r.decision, r.seeds_gt103, r.sefer_sys_point, r.mi_sys_point].join(','));
const csvText = csv.join('\n') + '\n';

const mdPath = opt('--md'); const csvPath = opt('--csv'); const chk = opt('--check');
if (mdPath) fs.writeFileSync(mdPath, md);
if (csvPath) fs.writeFileSync(csvPath, csvText);
if (chk) {
  if (rd(path.join(chk, 'p323_summary_all.md')) !== md || rd(path.join(chk, 'p323_summary_all.csv')) !== csvText) { console.error('p323_summary --check: committed board or CSV differ'); process.exit(1); }
  console.log('p323_summary --check: byte-identical');
}
if (!mdPath && !csvPath && !chk) process.stdout.write(md);
