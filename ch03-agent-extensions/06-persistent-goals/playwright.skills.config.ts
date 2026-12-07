import { execFileSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { defineConfig } from '@playwright/test';
const configPath=join(mkdtempSync(join(tmpdir(),'mini-codex-skills-')),'skills.toml');
writeFileSync(configPath,execFileSync('python3',['tests/e2e/fixtures/skills-config.py']));
export default defineConfig({testDir:'./tests/e2e',testMatch:'skills.spec.ts',workers:1,retries:0,timeout:30000,expect:{timeout:12000},
 reporter:[['list'],['json',{outputFile:'test-results/skills-results.json'}]],use:{baseURL:'http://127.0.0.1:1420',browserName:'chromium',trace:'retain-on-failure'},
 projects:['ko','en'].flatMap(locale=>[1280,900].map(width=>({name:`${locale}-${width}`,use:{locale,viewport:{width,height:width===1280?900:700}}}))),
 webServer:[{command:'python3 backend/src/mini_codex_backend/server.py --fixture --config "$MINI_CODEX_FIXTURE_CONFIG"',port:8765,reuseExistingServer:false,env:{MINI_CODEX_FIXTURE_CONFIG:configPath,OPENAI_API_KEY:'',MINI_CODEX_SQLITE_HOME:`test-results/skills-db-${process.pid}`}},{command:'npm run dev',port:1420,reuseExistingServer:false}]
});
