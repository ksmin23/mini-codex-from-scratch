// Pure guard: do not trust the backend's current selection for a paid proof.
export function assertProofTarget(refs,conversation,workspace,snapshots,source,expectedEntries){
 const project=workspace?.projects?.find(p=>p.id===refs.project_id);
 const snapshot=snapshots?.find(s=>s.id===refs.snapshot_id);
 if(conversation?.id!==refs.conversation_id||conversation.project_id!==refs.project_id||!Array.isArray(conversation.runs)||conversation.runs.length!==0||
    !project||!snapshot||snapshot.project_id!==refs.project_id||project.folder?.path!==source||snapshot.connection?.path!==source||
    project.folder?.id!==snapshot.connection?.id||project.folder_revision!==snapshot.folder_revision||project.snapshot?.id!==refs.snapshot_id||
    project.folder_status!=='folderConnected'||JSON.stringify(snapshot.entries?.map(e=>e.path).sort())!==JSON.stringify(['app.py','tests/test_app.py'])||
    JSON.stringify(snapshot.entries.map(e=>[e.path,e.size,e.sha256]).sort())!==JSON.stringify(expectedEntries.map(e=>[e.path,e.size,e.sha256]).sort())){
  throw Error('Synthetic proof target mismatch; no input sent');
 }
}
