import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests/e2e',testMatch:'foundation.spec.ts',workers:1,retries:0,timeout:30000,expect:{timeout:10000},
 reporter:[['list'],['json',{outputFile:'test-results/foundation-results.json'}]],use:{baseURL:'http://127.0.0.1:1420',browserName:'chromium',trace:'retain-on-failure'},
 projects:['ko','en'].flatMap(locale=>[1280,900].map(width=>({name:`${locale}-${width}`,use:{locale,viewport:{width,height:width===1280?900:700}}}))),
 webServer:[{command:'python3 backend/src/mini_codex_backend/server.py --fixture --config tests/e2e/fixtures/empty.toml',port:8765,reuseExistingServer:false,env:{OPENAI_API_KEY:'',MINI_CODEX_SQLITE_HOME:`test-results/foundation-db-${process.pid}`}},{command:'npm run dev',port:1420,reuseExistingServer:false}]
});
