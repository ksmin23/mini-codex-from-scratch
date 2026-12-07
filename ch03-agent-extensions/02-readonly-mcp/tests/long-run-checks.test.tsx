import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {spawnSync} from 'node:child_process';
// The checker is Python; its detailed tests live alongside backend unittest discovery.
test('Long-run browser CLI refuses missing explicit proof arguments before network/input',()=>{const result=spawnSync(process.execPath,['tests/support/long-run/browser_live.mjs'],{encoding:'utf8'});assert.notEqual(result.status,0);assert.match(result.stderr,/fresh explicit proof\/output required/);});
