import {test}from 'node:test';
import assert from 'node:assert/strict';
import {createElement}from 'react';
import {renderToStaticMarkup}from 'react-dom/server';
import {WorkProgress,type WorkRun}from '../src/components/WorkProgress';
import ko from '../src/i18n/locales/ko.json';
import en from '../src/i18n/locales/en.json';
for(const t of [ko,en])test('Tool failure and instruction acceptance use independent labels: '+t.workProgress,()=>{
 const run:WorkRun={session_id:'s',turn_id:'turn',id:'r',status:'completed',progress_state:'reconciled',progress_truncated:false,activity_usage:null,events:[{id:'item:c',item_id:'c',turn_id:'turn',kind:'command_execution',status:'failed',command:'<script>unsafe</script>',observed_at:'2026-11-26T00:00:00Z',last_observed_at:'2026-11-26T00:00:00Z',time_source:'stream_receipt',source:'stream+history',event_ids:['e']}]};
 const html=renderToStaticMarkup(createElement(WorkProgress,{run,t,messages:[{intent:'request',id:'primary',text:'ordinary primary request',intended_run_id:'r',actual_run_id:'r',delivery_state:'submitted'},{intent:'steering',id:'m',text:'a direction',intended_run_id:'r',actual_run_id:'r',delivery_state:'accepted',created_at:'2026-11-26T00:00:01Z'}],onRefresh:()=>{}}));
 assert.ok(!html.includes('ordinary primary request'));assert.ok(html.includes(t.failed));assert.ok(html.includes(t.delivery_accepted));assert.ok(!html.includes(t.delivery_failed));assert.ok(!html.includes('<script>'));assert.ok(html.includes('&lt;script&gt;'));assert.ok(html.includes(t.workTimePolicy));assert.ok(html.includes(t.workCausality));assert.ok(!html.startsWith('<details open'));assert.ok(html.includes(t.workRefresh));
 const fixture=renderToStaticMarkup(createElement(WorkProgress,{run:{...run,events:[],progress_state:'not_observed',settings_status:'fixture'},t,messages:[],onRefresh:()=>{}}));assert.ok(!fixture.includes(t.workRefresh));
});
