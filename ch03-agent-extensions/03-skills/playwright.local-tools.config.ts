import {defineConfig} from '@playwright/test';
import common from './playwright.config';
export default defineConfig({...common,testIgnore:[],testMatch:'**/local-tools.spec.ts',timeout:45000,
reporter:[['list'],['json',{outputFile:'test-results/local-tools-results.json'}]],
webServer:[{command:'node tests/local-tools-server.mjs',port:8765,reuseExistingServer:false},{command:'npm run dev',url:'http://127.0.0.1:1420',reuseExistingServer:false}]});
