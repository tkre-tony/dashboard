// PropertyAtlas — run the app's own project-page section code outside the browser (S472).
//   node tools/app_sections.js index.html in.jsonl out.jsonl
// in.jsonl: one building per line {k, res, rows:[caveat rows as the RPC returns them], pairs:{sell_id:{buy_date,buy_price}}}
// out.jsonl: {k, stats, vol} = bfStatsHTML() and volumeChartSVG() exactly as the live page renders them.
// Every top-level function of index.html is loaded (inert until called); a constant it needs is added on demand.
// Needs acorn (npm i acorn).
const fs = require('fs'), vm = require('vm'), acorn = require('acorn');
const [, , idx, inp, outp] = process.argv;
const html = fs.readFileSync(idx, 'utf8');
const scripts = [...html.matchAll(/<script(?![^>]*(?:application\/ld\+json|src=))(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const fn = {}, decl = {};
for (const src of scripts) {
  let ast; try { ast = acorn.parse(src, { ecmaVersion: 'latest', sourceType: 'script' }); } catch (e) { continue; }
  for (const n of ast.body) {
    if (n.type === 'FunctionDeclaration' && n.id) fn[n.id.name] = src.slice(n.start, n.end);
    if (n.type === 'VariableDeclaration') for (const d of n.declarations)
      if (d.id.type === 'Identifier' && d.init) decl[d.id.name] = src.slice(d.start, d.end);
  }
}
const ctx = { console, Math, Date, JSON, Object, Array, String, Number, Set, Map, RegExp, isNaN, parseInt, parseFloat,
  window: {}, CUR_PIN: null, BLD_TXNS: null, BLD_PAIRS: {}, BF_UMIX_SRC: null, BF_UMIX: null, BF_UMIX_KEY: null, BF_VGRAN: 'm' };
vm.createContext(ctx);
vm.runInContext(Object.values(fn).join('\n'), ctx);
const added = new Set();
function call(expr) {
  for (let i = 0; i < 40; i++) {
    try { return vm.runInContext(expr, ctx); }
    catch (e) {
      const m = /^(\w+) is not defined$/.exec(e && e.message || '');
      if (!m || added.has(m[1]) || !decl[m[1]]) throw e;
      added.add(m[1]); vm.runInContext('var ' + decl[m[1]] + ';', ctx);
    }
  }
}
const out = fs.createWriteStream(outp);
for (const line of fs.readFileSync(inp, 'utf8').split('\n')) {
  if (!line.trim()) continue;
  const b = JSON.parse(line);
  ctx.__rows = b.rows; ctx.__pairs = b.pairs || {}; ctx.__res = !!b.res;
  call('CUR_PIN={res:__res}; BLD_TXNS=__rows.map(rowToCaveat); BLD_PAIRS=__pairs; BF_VGRAN="m";');
  const stats = call('bfStatsHTML()'), vol = call('volumeChartSVG(BLD_TXNS)');
  out.write(JSON.stringify({ k: b.k, stats, vol }) + '\n');
}
out.end(); console.error('app_sections: constants loaded on demand: ' + [...added].join(', '));
