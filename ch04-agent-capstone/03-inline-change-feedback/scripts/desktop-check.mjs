#!/usr/bin/env node
/** Read-only Santa gate for this project's macOS debug bundle. Never changes rules. */
import {createHash} from 'node:crypto';
import {readFileSync,existsSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {dirname,join,resolve} from 'node:path';
export function validateDecision(rows,paths,hashes){
 if(paths.length===2 && hashes[0]!==hashes[1])throw Error('개발 원본과 번들의 SHA-256이 다릅니다. 번들 후처리/재서명을 확인하세요.');
 return paths.map((path,i)=>{
  const row=rows.find(r=>r.Path===path);
  if(!row||row['SHA-256']!==hashes[i])throw Error('Santa 조회 대상 또는 해시가 현재 파일과 일치하지 않습니다.');
  if([row.Rule,row['Expected Decision']].some(value=>String(value).includes('Could not communicate with daemon')))throw Error('Santa 데몬 조회 실패. 샌드박스 밖 일반 터미널에서 desktop:check를 다시 확인하세요. 데몬 장애나 차단으로 단정하지 않으며 실행하지 않습니다.');
  if(row.Rule==='None'&&String(row['Expected Decision']).startsWith('Unknown'))throw Error('현재 빌드의 Santa 허용 규칙이 없습니다 (Rule None / Unknown). 실행하지 않습니다. 관리자에게 전이 허용 상태와 Santa 2026.9 이후 관련 수정 포함 버전을 확인하세요. 재빌드·재서명으로 우회하지 마세요.');
  if(row['Expected Decision']!=='Allowed by rule'||!/^Allowed \(/.test(row.Rule||''))throw Error('현재 바이너리의 Santa 허용이 확인되지 않았습니다. 실행하지 않습니다. 차단/미확인 판정은 관리자에게 확인하세요.');
  return {path,sha256:hashes[i],rule:row.Rule.split('\n')[0],decision:row['Expected Decision']};
 });
}
function hash(path){return createHash('sha256').update(readFileSync(path)).digest('hex');}
export function inspect(root,run=spawnSync){
 const paths=[join(root,'src-tauri/target/debug/mini-codex-app'),join(root,'src-tauri/target/debug/bundle/macos/Mini-Codex.app/Contents/MacOS/mini-codex-app')];
 if(!paths.every(existsSync))throw Error('debug 번들이 없습니다. npm run desktop:build로 먼저 빌드하세요.');
 return inspectFiles(paths,run);
}
function inspectFiles(paths,run){
 const before=paths.map(hash);
 const result=run('santactl',['fileinfo','--json','--key','Path','--key','SHA-256','--key','Rule','--key','Expected Decision',...paths],{encoding:'utf8',timeout:15000});
 if(result.error||result.status!==0)throw Error('Santa 데몬 조회 실패. 일반 터미널에서 재확인하세요. 실패를 허용으로 취급하지 않습니다.');
 let rows;try{rows=JSON.parse(result.stdout);}catch{throw Error('Santa 응답을 해석하지 못했습니다.');}
 if(!Array.isArray(rows))throw Error('Santa 응답 형식이 잘못됐습니다.');
 const checked=validateDecision(rows,paths,before);
 if(paths.some((p,i)=>hash(p)!==before[i]))throw Error('검사 중 파일이 변경됐습니다. 실행하지 않습니다.');
 return checked;
}
// Cargo supplies the running helper's exact path through build.rs. Manual
// diagnostics can use the same command with a path from Cargo's error log.
export function checkBuildHelper(path,run=spawnSync){
 const target=resolve(path);
 try{
  const [decision]=inspectFiles([target],run);
  console.log(`Santa ${decision.decision}: ${target} (${decision.sha256})`);
 }catch(error){throw Error(`Cargo 도우미 점검 실패: ${target}\n${error.message}`);}
}
export function assertBuildReady(run=spawnSync){
 const state=run('/usr/bin/pgrep',['-x','mini-codex-app'],{encoding:'utf8',timeout:5000});
 if(state.error||![0,1].includes(state.status))throw Error('실행 중 앱 확인 실패. 빌드를 시작하지 않습니다.');
 if(state.status===0)throw Error('Mini-Codex 앱을 종료한 뒤 빌드하세요. 실행 중 번들을 교체하지 않습니다.');
}
export function main(args,run=spawnSync){
 if(process.platform!=='darwin')throw Error('이 명령은 Santa가 설치된 macOS 개발 환경 전용입니다.');
 if(args[0]==='--helper' && args.length===2){checkBuildHelper(args[1],run);return;}
 if(args.length>1||args.some(a=>!['--open','--check','--build-ready'].includes(a)))throw Error('usage: node scripts/desktop-check.mjs [--check | --open | --build-ready | --helper PATH]');
 if(args.includes('--build-ready')){assertBuildReady(run);return;}
 const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
 const checked=inspect(root,run);console.log(JSON.stringify({status:'allowed',checked},null,2));
 if(args.includes('--open')){
  if(checked.some(row=>hash(row.path)!==row.sha256))throw Error('실행 전 파일이 변경됐습니다.');
  const launch=run('/usr/bin/open',['-a',join(root,'src-tauri/target/debug/bundle/macos/Mini-Codex.app')],{encoding:'utf8',timeout:15000});
  if(launch.error||launch.status!==0)throw Error('앱 실행 요청이 실패했습니다. 재빌드/실행을 반복하지 말고 차단 상세를 확인하세요.');
 }
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 try{main(process.argv.slice(2));}catch(e){console.error(e.message);process.exitCode=1;}
}
