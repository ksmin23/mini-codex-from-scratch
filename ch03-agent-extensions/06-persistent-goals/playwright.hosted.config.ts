import {defineConfig} from '@playwright/test';
import common from './playwright.workspace.config';
export default defineConfig({...common,testMatch:'**/snapshot-hosted.spec.ts',reporter:[['list'],['json',{outputFile:'test-results/hosted-results.json'}]]});
