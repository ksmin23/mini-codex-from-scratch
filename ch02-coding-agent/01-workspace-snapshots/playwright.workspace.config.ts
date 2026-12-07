import {defineConfig} from '@playwright/test';
import common from './playwright.config';
export default defineConfig({...common,testIgnore:[],testMatch:'**/workspace.spec.ts',
 reporter:[['list'],['json',{outputFile:'test-results/workspace-results.json'}]],
 webServer:[{command:'node tests/workspace-server.mjs',port:8765,reuseExistingServer:false},{command:'npm run dev',url:'http://127.0.0.1:1420',reuseExistingServer:false}]
});
