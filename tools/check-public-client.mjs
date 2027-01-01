import { execFileSync } from 'node:child_process';
import { prepareClient } from '../server/quick.js';
import assert from 'node:assert/strict';

const binary = await prepareClient();
const info = execFileSync(binary,['--version'], { encoding: 'utf8' });
assert.match(info,/cloudflared version 2026\.12\.2/);
console.log(info);
