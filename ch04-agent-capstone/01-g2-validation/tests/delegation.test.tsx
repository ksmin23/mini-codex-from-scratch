import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {DelegationCard,type DelegationState} from '../src/components/Delegation';
import en from '../src/i18n/locales/en.json';import ko from '../src/i18n/locales/ko.json';
test('SA-10 read-only delegation labels, evidence and explicit continue in both locales',()=>{
 for(const t of [en,ko]){
 const value={role:'parent',phase:'awaiting_continue',profile:'docs-researcher-v1',fixture:true,child_run_id:'child',budget_owner:'budget',child:{id:'child',status:'completed',text:'**reference**',session_id:'sid',turn_id:'tid'}} as DelegationState;
 const html=renderToStaticMarkup(createElement(DelegationCard,{value,t,onContinue:()=>{}}));
 for(const label of [t.delegationTitle,t.delegationScope,t.delegationContinue,t.delegationAppManaged,t.fixture])assert.ok(html.includes(label));
 assert.ok(html.includes('role="status"'));assert.ok(html.includes('sid'));
 assert.equal(renderToStaticMarkup(createElement(DelegationCard,{t,onContinue:()=>{}})),'');
 }
});

test('MCP call guard explains its stop independently of token and time budgets',()=>{
 for(const t of [en,ko]){
 const value={role:'parent',phase:'held',child:{id:'child',status:'cancelling',text:'',session_id:null,turn_id:null,mcp:{stop_reason:'mcpCallLimit',observed_calls:5}}} as DelegationState;
 const html=renderToStaticMarkup(createElement(DelegationCard,{value,t,onContinue:()=>{}}));
 assert.ok(html.includes(t.mcpCallLimit));assert.ok(html.includes('role="alert"'));assert.ok(!html.includes(t.budgetRunTime));
 }
});
