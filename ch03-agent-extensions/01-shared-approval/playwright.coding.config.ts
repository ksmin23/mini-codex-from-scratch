import {defineConfig} from '@playwright/test';
import common from './playwright.workspace.config';
export default defineConfig({...common,testMatch:'**/coding.spec.ts',reporter:[['list'],['json',{outputFile:'test-results/coding-results.json'}]]});
