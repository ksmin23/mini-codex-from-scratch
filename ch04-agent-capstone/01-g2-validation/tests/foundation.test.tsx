import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {FoundationCard,newerFoundation,type FoundationSnapshot} from '../src/components/Foundation';
import en from '../src/i18n/locales/en.json';
import ko from '../src/i18n/locales/ko.json';
test('BASE-08 late poll cannot replace a newer foundation mutation',()=>{
 const newer={revision:4,goals:[],records:[],last_checked_at:3} as FoundationSnapshot;
 const old={...newer,revision:3};assert.equal(newerFoundation(newer,old),newer);assert.equal(newerFoundation(old,newer),newer);
});
test('BASE-08 both languages clearly label the simulator and all foundation errors',()=>{
 for(const t of [ko,en]){
  const html=renderToStaticMarkup(createElement(FoundationCard,{cid:'fixture',t}));assert.ok(html.includes(t.foundationFixture));assert.ok(html.includes(t.foundationTitle));
  for(const state of ['draft','ready','running','paused_user','awaiting_user','paused_budget','failed','stopping','cancelled','completed'])assert.ok((t as Record<string,string>)['foundationState_'+state]);
 }
});
