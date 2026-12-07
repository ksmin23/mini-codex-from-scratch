import {mkdirSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';import {tmpdir} from 'node:os';import {spawn} from 'node:child_process';
const home=mkdtempSync(join(tmpdir(),'mini-budget-fixture-')),root=join(home,'source');mkdirSync(join(root,'tests'),{recursive:true});
writeFileSync(join(root,'tests/test_demo.py'),'import unittest\nclass Demo(unittest.TestCase):\n def test_sum(self):self.assertEqual(2+3,5)\n');
const config=join(home,'config.toml');writeFileSync(config,'[mini_codex.budget]\nrun_timeout_seconds=4\napproval_wait_timeout_seconds=1\n');
const child=spawn('python3', ['backend/src/mini_codex_backend/server.py','--fixture','--config',config,'--sqlite-home',join(home,'db'),'--workspace-fixture-root',root],{stdio:'inherit',env:{...process.env,OPENAI_API_KEY:''}});
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>child.kill(signal));
child.on('exit',code=>{rmSync(home,{recursive:true,force:true});process.exit(code||0);});
