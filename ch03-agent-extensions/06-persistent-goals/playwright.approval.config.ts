import {defineConfig} from '@playwright/test';
import common from './playwright.workspace.config';
export default defineConfig({...common,testMatch:'**/approval.spec.ts',reporter:[['list'],['json',{outputFile:'test-results/approval-results.json'}]]});
