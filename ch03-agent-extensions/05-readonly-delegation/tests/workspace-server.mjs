import {mkdirSync,writeFileSync,symlinkSync,existsSync,mkdtempSync,rmSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {spawn} from 'node:child_process';
import {tmpdir} from 'node:os';
// Isolated disposable inputs; never operate on a user's connected source folder.
const home=mkdtempSync(join(tmpdir(),'mini-codex-workspace-'));
const root=join(home,'demo-api');mkdirSync(root,{recursive:true});
writeFileSync(join(root,'app.py'),'def greeting(name):\n    return "Hello " + name\n');
writeFileSync(join(root,'README.md'),'# Demo API\n\nSynthetic local workspace input.\n');
writeFileSync(join(root,'.gitignore'),'*.log\n');writeFileSync(join(root,'debug.log'),'ignored');
writeFileSync(join(root,'.env.local'),'EXAMPLE_CREDENTIAL=synthetic-not-a-key\n');
writeFileSync(join(root,'image.bin'),Buffer.from([0,255]));
if(process.platform!=='win32')symlinkSync('/tmp',join(root,'external-link'));
const child=spawn('python3', ['backend/src/mini_codex_backend/server.py','--fixture','--config','tests/e2e/fixtures/empty.toml','--sqlite-home',join(home,'db'),'--workspace-fixture-root',root],{stdio:'inherit',env:{...process.env,OPENAI_API_KEY:''}});
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>child.kill(signal));
child.on('exit',code=>{rmSync(home,{recursive:true,force:true});process.exit(code||0);});
