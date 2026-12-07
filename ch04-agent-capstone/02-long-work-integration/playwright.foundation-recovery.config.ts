import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests/lifecycle',testMatch:'foundation-recovery.spec.ts',workers:1,retries:0,timeout:45000,expect:{timeout:10000},
 reporter:[['list'],['json',{outputFile:'test-results/foundation-recovery-results.json'}]],use:{baseURL:'http://127.0.0.1:1420',browserName:'chromium'},
 projects:['ko','en'].flatMap(locale=>[1280,900].map(width=>({name:`${locale}-${width}`,use:{locale,viewport:{width,height:width===1280?900:700}}}))),
 webServer:[{command:'npm run dev',port:1420,reuseExistingServer:false}]
});
