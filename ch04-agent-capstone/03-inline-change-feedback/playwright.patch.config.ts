import {defineConfig} from '@playwright/test';
import common from './playwright.workspace.config';
export default defineConfig({...common,testMatch:'**/patch.spec.ts',reporter:[['list'],['json',{outputFile:'test-results/patch-results.json'}]]});
