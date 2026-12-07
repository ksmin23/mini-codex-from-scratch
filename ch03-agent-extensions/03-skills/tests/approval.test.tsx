import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {ApprovalSummary,ApprovalDetails} from '../src/components/Approval';
import ko from '../src/i18n/locales/ko.json';
import en from '../src/i18n/locales/en.json';
test('Approval distinguishes historical policy from failed current lookup in both languages',()=>{
 for(const t of [ko,en]){
  const html=renderToStaticMarkup(createElement(ApprovalSummary,{t,run:{coding_task:true,session_id:'s',approval_state:'confirmed',submission_state:'submitted',approval_check:{state:'unknown',reason:'approvalLookupFailed',review:null,checked_at:'time',session_id:'s',turn_id:'t'}},onCheck:()=>{}}));
  assert.ok(html.includes(t.approvalState_confirmed));assert.ok(html.includes(t.approvalLookupFailed));assert.ok(html.includes(t.approvalInputSubmitted));assert.ok(!html.includes('auto_review →'));
 }
});
test('Noncoding policy is not a none-mode claim and details retain raw evidence',()=>{
 const html=renderToStaticMarkup(createElement(ApprovalDetails,{t:en,run:{coding_task:false}}));assert.ok(html.includes(en.approvalState_not_applicable));assert.ok(!html.includes('none'));
 const detail=renderToStaticMarkup(createElement(ApprovalDetails,{t:en,run:{coding_task:true,approval_requested:'auto_review',approval_confirmed:'auto_review'}}));assert.ok(detail.includes('auto_review'));assert.ok(detail.includes(en.approvalDecisionUnobserved));
});

test('A pending policy query retains execution evidence and prevents repeat lookup',()=>{
 const html=renderToStaticMarkup(createElement(ApprovalSummary,{t:en,run:{coding_task:true,session_id:'s',approval_state:'confirmed',approval_generation:2,approval_check:{generation:1,state:'confirmed',reason:null,review:'auto_review',checked_at:'prior',session_id:'s',turn_id:'t'}},onCheck:()=>{}}));
 assert.ok(html.includes(en.approvalState_confirmed));assert.ok(html.includes(en.approvalChecking));assert.ok(html.includes('disabled=""'));
});

test('None confirmation is labelled without claiming automatic review',()=>{
 const html=renderToStaticMarkup(createElement(ApprovalSummary,{t:en,run:{coding_task:true,session_id:'s',approval_requested:'none',approval_confirmed:'none',approval_state:'confirmed'},onCheck:()=>{}}));
 assert.ok(html.includes(en.approvalNone));assert.ok(html.includes(en.approvalState_confirmed));assert.ok(!html.includes(en.approvalAuto));
});
