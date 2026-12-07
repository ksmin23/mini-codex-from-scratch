import {defineConfig} from '@playwright/test';
import common from './playwright.config';
export default defineConfig({...common,testIgnore:[],testMatch:'**/budget.spec.ts',timeout:30000,
reporter:[['list'],['json',{outputFile:'test-results/budget-results.json'}]],
webServer:[{command:'node tests/budget-server.mjs',port:8765,reuseExistingServer:false},{command:'npm run dev',url:'http://127.0.0.1:1420',reuseExistingServer:false}]});
