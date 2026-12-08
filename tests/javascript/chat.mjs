import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const root = new URL('../../', import.meta.url);
const read = path => fs.readFileSync(new URL(path, root), 'utf8');
const app = read('site/app.js');
const chat = read('site/chat.js');
const html = read('site/index.html');
for (const name of ['app.js', 'chat.js', 'encontros.js', 'amigos.js']) {
  new vm.Script(read(`site/${name}`), { filename: name });
}
assert(html.indexOf('src="app.js') < html.indexOf('src="chat.js'));
assert(html.includes('src="chat.js?v=cartaz-servidor" defer'));
// Exercita o parser extraído com o catálogo real, sem DOM ou rede.
const scope = vm.createContext({ window: {} });
vm.runInContext(read('site/data/locais.js'), scope);
vm.runInContext(`
  const norm = s => (s || '').normalize('NFD').replace(/\\p{Diacritic}/gu, '').toLowerCase();
  const LOCAIS = window.PA_LOCAIS;
  const RAS = [...new Set(LOCAIS.map(r => r.ra).filter(Boolean))];
`, scope);
vm.runInContext(chat.slice(chat.indexOf('const ASK_TYPES'), chat.indexOf('const geoCache')), scope);
const result = vm.runInContext('parseQuestion("campo de futebol em Taguatinga")', scope);
assert.deepEqual(Array.from(result.tipos), ['campo']);
assert.equal(result.raNome, 'Taguatinga');
console.log('JavaScript: sintaxe, ordem de carregamento e parser com catálogo real OK');
