import {test} from 'node:test';
import {createElement} from 'react';
import assert from 'node:assert/strict';
import {renderToStaticMarkup} from 'react-dom/server';
import {BudgetSummary,type Budget} from '../src/components/Budget';
import ko from '../src/i18n/locales/ko.json';
import en from '../src/i18n/locales/en.json';
for(const t of [ko,en])test('Budget shows unknown usage and independent stop reason: '+t.budgetTitle,()=>{
 const budget:Budget={confirmation:'confirmed',state:'stop_requested',reason:'budgetApprovalTime',cancel_state:'unknown',deadline_at:123456,run_tokens:null,session_tokens:null,consumed_cents:null,input_keys:['key'],limits:{run_timeout_seconds:600,approval_wait_timeout_seconds:120,run_token_limit:160000},session_policy:{spend_limit_cents:100,token_limit:240000,max_inputs:20}};
 const html=renderToStaticMarkup(createElement(BudgetSummary,{budget,t,remote:null}));
 assert.ok(html.includes(t.budgetUnknown));assert.ok(html.includes(t.budgetApprovalTime));assert.ok(html.includes(t.budgetCancel_unknown));assert.ok(html.includes(t.budgetNote));assert.ok(!html.includes(t.budgetSessionTokens));assert.ok(!html.includes(t.budgetInputs));
 const legacy=renderToStaticMarkup(createElement(BudgetSummary,{budget:null,t,remote:null}));assert.ok(legacy.includes(t.budgetDisabled));assert.ok(!legacy.includes('USD cents'));
});
