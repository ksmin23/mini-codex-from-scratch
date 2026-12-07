/** Audit arrival order does not determine which Step owns the current proposal. */
export function currentGoalDecision<D extends {source_run_id:string}>(goal:{steps:{run_id:string}[];decisions:D[]}):D|undefined {
 const runId=goal.steps.at(-1)?.run_id;
 return goal.decisions.filter(d=>d.source_run_id===runId).at(-1);
}

/** Independent of the displayed reason: deadline/recovery can coexist with conflict. */
export function goalHistoryConflict(goal:{steps:{run_id:string}[];decisions:{source_run_id:string;valid:boolean}[]}):boolean {
 return goal.steps.slice(0,-1).some(step=>goal.decisions.filter(d=>d.source_run_id===step.run_id).at(-1)?.valid===false);
}
