import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {norm} from '../../site/mapa-util.mjs';

const root = new URL('../../', import.meta.url);
const read = path => fs.readFileSync(new URL(path, root), 'utf8');
const chat = read('site/chat.js');
const html = read('site/index.html');
const start = read('site/iniciar.mjs');
new vm.Script(read('site/amigos.js'), { filename: 'amigos.js' });
// O ?v= renova o cache do navegador a cada versão publicada.
assert(/type="module" src="iniciar\.mjs(\?v=[^"]*)?"/.test(html));
assert(html.indexOf('src="amigos.js') < html.indexOf('src="iniciar.mjs'));
assert(start.indexOf('./app.js') < start.indexOf('./chat.js'));
assert(start.indexOf('./contribuicoes.js') < start.indexOf('./encontros.js'));
// Exercita o parser extraído com o catálogo real, sem DOM ou rede.
const scope = vm.createContext({ window: {}, norm });
vm.runInContext(read('site/data/locais.js'), scope);
vm.runInContext(`
  const LOCAIS = window.PA_LOCAIS;
  const RAS = [...new Set(LOCAIS.map(r => r.ra).filter(Boolean))];
`, scope);
vm.runInContext(chat.slice(chat.indexOf('const ASK_TYPES'), chat.indexOf('const geoCache')), scope);
const result = vm.runInContext('parseQuestion("campo de futebol em Taguatinga")', scope);
assert.deepEqual(Array.from(result.tipos), ['campo']);
assert.equal(result.raNome, 'Taguatinga');
// A aba Dúvidas mostra exemplos clicáveis ligados à pesquisa.
assert((html.match(/class="duv-ex"/g) || []).length >= 3);
assert(chat.includes('$$(".duv-ex")'));
console.log('JavaScript: sintaxe, ordem de carregamento e parser com catálogo real OK');
