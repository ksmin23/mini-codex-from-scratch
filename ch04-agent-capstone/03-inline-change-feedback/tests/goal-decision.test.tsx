import test from 'node:test';
import assert from 'node:assert/strict';
import {currentGoalDecision,goalHistoryConflict} from '../src/goal-decision';
test('late old-step invalidation cannot replace the current proposal or request version',()=>{
 const current={source_run_id:'second',version:2,valid:true};
 const goal={steps:[{run_id:'first'},{run_id:'second'}],decisions:[{source_run_id:'first',version:1,valid:true},current,{source_run_id:'first',version:3,valid:false}]};
 assert.equal(currentGoalDecision(goal),current);
 assert.equal(currentGoalDecision({...goal,decisions:[...goal.decisions,{...current,version:4,valid:false}]} )?.version,4);
 assert.equal(currentGoalDecision({steps:[],decisions:goal.decisions}),undefined);
});

test('history conflict remains a gate when deadline or restart changes the reason',()=>{
 const g={steps:[{run_id:'first'},{run_id:'second'}],decisions:[{source_run_id:'first',valid:true},{source_run_id:'second',valid:true},{source_run_id:'first',valid:false}]};
 for(const reason of ['goalDeadline','goalRecovered','goalHistoryConflict'])assert.equal(goalHistoryConflict({...g,...{reason}}),true);
 assert.equal(goalHistoryConflict({...g,decisions:[...g.decisions,{source_run_id:'first',valid:true}]}),false);
 assert.equal(goalHistoryConflict({steps:[{run_id:'first'}],decisions:[{source_run_id:'first',valid:false}]}),false);
});
