import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {SkillRun,SkillSelection,newerSkillSelection,type Skill} from '../src/components/Skills';
import en from '../src/i18n/locales/en.json';
const skill:Skill={id:'docs-research',name:'docs-research',description:'Public docs',bundle_hash:'a'.repeat(64),zip_sha256:'b'.repeat(64),manifest:[],available:true};
test('Skill late response cannot overwrite newer cleared selection',()=>{
 const latest={revision:3,skill:null};assert.deepEqual(newerSkillSelection(latest,{revision:2,skill}),latest);assert.deepEqual(newerSkillSelection(undefined,latest),latest);
});
test('Unavailable unbound Skill can be removed; bound Skill stays locked',()=>{
 const props={t:en,skills:[],selected:skill,disabled:false,onChange:()=>{}};
 const unbound=renderToStaticMarkup(createElement(SkillSelection,{...props,bound:false}));assert.ok(!unbound.includes('disabled=""'));
 const bound=renderToStaticMarkup(createElement(SkillSelection,{...props,bound:true}));assert.ok(bound.includes('disabled=""'));assert.ok(bound.includes(en.skillLocked));
});
test('Skill installation alone does not claim use; shared hosted review is visible without coding flag',()=>{
 const run={id:'r',session_id:'s',status:'completed',coding_task:false,skill,skill_state:'installed',skill_read:null,approval_requested:'none',approval_state:'confirmed'};
 const html=renderToStaticMarkup(createElement(SkillRun,{run,t:en,onCheck:()=>{},onResume:()=>{}}));assert.ok(html.includes(en.skillReadUnconfirmed));assert.ok(html.includes(en.approvalNone));assert.ok(!html.includes(en.skillReadObserved));
});
test('Fixture review warning appears once in a Skill card',()=>{
 const run={id:'r',session_id:'s',status:'cancelled',coding_task:false,skill,skill_state:'installed',skill_read:null,submission_state:'fixture',approval_requested:'auto_review',approval_state:'unknown',approval_reason:'approvalFixture'};
 const html=renderToStaticMarkup(createElement(SkillRun,{run,t:en,onCheck:()=>{},onResume:()=>{}}));assert.equal(html.split(en.approvalFixture).length-1,1);
});
