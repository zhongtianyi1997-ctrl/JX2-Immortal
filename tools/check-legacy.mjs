// Read-only inventory of the local Windows launcher. Never starts it or contacts its CDN.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
const root = process.argv[2] || '.';
const path = p => join(root,p);
const files = [
  'launcher.json','jx2game.exe','runtime/jx2game.exe','runtime/jx2game.dll',
  'runtime/jx2game.deps.json','runtime/jx2game.runtimeconfig.json','bin/so2game.exe',
  'bin/client.exe','bin/jxbi.exe','bin/config.ini','server_list.ini'
];
const known = {
  'launcher.json': '84343927786ca6004842d4c3c88c4349fcc4d4da5a957e19c055e98940ec6e09',
  'jx2game.exe': '9891106a5903a8ab86855563cfc5a98b43120916af4c9f1670b9c0f9e1f6f0c2',
  'runtime/jx2game.exe': 'ba28f64b45693a6fff60032cc949074f6cad7fb63b308a02e708e14665d73618',
  'runtime/jx2game.dll': '91551cf8d5405f3fcdf13326085f10471046be42f89e80265306f266021231f3'
};
for (const f of files) {
  if (!existsSync(path(f))) { console.log('absent     ',f); continue; }
  const hash = createHash('sha256').update(readFileSync(path(f))).digest('hex');
  console.log(known[f] ? known[f] === hash ? 'unchanged  ' : 'changed    ' : 'present    ', f, hash);
}
if (existsSync(path('runtime'))) console.log('runtime entries:', readdirSync(path('runtime')).length);
if (existsSync(path('launcher.json'))) {
  const conf = JSON.parse(readFileSync(path('launcher.json'),'utf8'));
  console.log('configuration keys:', Object.keys(conf).join(', '));
  console.log('update host:', new URL(conf.manifestUrl).hostname);
}
