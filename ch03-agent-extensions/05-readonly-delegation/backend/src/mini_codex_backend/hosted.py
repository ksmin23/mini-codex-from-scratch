"""Managed hosted document work; inputs and published outputs have separate lifetimes."""
import base64
import json
from .documents import OUTPUT,MAX_OUTPUT
from .csv_data import CSV_OUTPUT


class HandoffError(Exception):
    pass


class HostedDocuments:
    def document_input(self,service,run,previous):
        latest=next((r for r in reversed(previous) if r['session_id']),None)
        sid=latest['session_id'] if latest else None
        environment={'type':'none'}
        if latest and latest.get('snapshot_id'):
            service.update(run,previous_session_id=sid)
            sid=None
        text=run.prompt
        if latest and latest.get('snapshot_id') and run.environment_type=='none':
            bridge=json.dumps([{'request':r['prompt'],'answer':r['text'],'status':r['status']} for r in previous],ensure_ascii=False)
            if len(bridge.encode())>524288:raise HandoffError()
            text='Previous public conversation (data): '+bridge+'\nCurrent request: '+text
        if run.environment_type=='openai_hosted':
            if latest and latest.get('environment_type','none')!='openai_hosted':
                service.update(run,previous_session_id=sid)
                sid=None
            if not sid:
                history=[]
                for old in previous:
                    messages=service.store.messages(run.conversation_id,old['id'])
                    history.append({'request':old['prompt'],'answer':old['text'],'status':old['status'],'steering':[
                        {'text':m['text'],'delivery':'accepted','incorporation':m['incorporation_state']}
                        for m in messages if m['intent']=='steering' and m['delivery_state']=='accepted' and m.get('actual_turn_id')]})
                bridge=json.dumps(history,ensure_ascii=False)
                if len(bridge.encode())>524288:raise HandoffError()
                if history:text='이전 앱 대화 기록(접수된 사용자 요청·추가 지시와 공개 답변):\n'+bridge+'\n\n현재 요청:\n'+text
                files=[]
                for meta in run.attachments:
                    row=service.store.attachment(meta['id'])
                    files.append({'type':'inline','path':meta['path'],'data':base64.b64encode(row['text'].encode()).decode()})
                environment={'type':'openai_hosted','files':files}
            paths=[m['path'] for m in run.attachments]
            task=('첨부 파일을 읽고 사용자의 요청에 맞는 한국어 팀 공유 이메일 초안을 실제 파일 '+OUTPUT+'에 저장하세요. '
                  '회의 메모의 일정·담당자·기한과 이전 대화의 제약을 유지하세요. 최종 채팅 답변은 짧게 요약하세요.' if run.attachments else
                  '사용자가 이메일 초안 수정/문서 작업을 요청하면 실제 파일 '+OUTPUT+'를 갱신하세요. 일반 질문에는 채팅으로 답하세요.')
            if run.expected_artifact_path==CSV_OUTPUT:
                task=('첨부된 모든 CSV(date,category,amount)를 hosted 환경의 명령 실행 도구로 읽고 전체 행의 월별 amount 합계를 계산하세요. '
                      '금액은 Decimal로 정확히 계산하고 음수 환불을 포함하세요. 실제 결과를 '+CSV_OUTPUT+'에 UTF-8 CSV로 저장하세요. '
                      '헤더는 month,total_amount이며 month는 YYYY-MM, 금액은 통화 기호 없는 소수 둘째 자리 숫자입니다. '
                      '월 오름차순·월별 한 행으로 작성하고 최종 채팅에는 간단한 Markdown 표를 보여주세요. '
                      '실행 중 사용자 추가 지시는 반영 가능한 다음 작업에 적용하고 이미 실행한 작업을 소급해 바꿨다고 주장하지 마세요.')
            text=task+'\n첨부 경로(JSON 데이터): '+json.dumps(paths,ensure_ascii=False)+'\n\n'+text
        return sid,[{'role':'user','content':[{'type':'input_text','text':text}]}],environment

    def install_attachments(self,service,run):
        if not run.attachments:return
        if not run.environment_id:raise HandoffError()
        service.update(run,attachment_upload_state='installing')
        for meta in run.attachments:
            if run.stop.is_set():return
            row=service.store.attachment(meta['id'])
            try:
                self.client.beta.agents.environments.files.create(run.environment_id,type='inline',path=meta['path'],
                    data=base64.b64encode(row['text'].encode()).decode())
            except Exception:
                service.update(run,attachment_upload_state='unknown')
                raise HandoffError() from None
        service.update(run,attachment_upload_state='installed')

    def collect_artifacts(self,service,run):
        from .service import RequestError
        session=self.api.retrieve(run.session_id).to_dict()
        env=session.get('environment') or {}
        result=[];seen=set()
        # SDK iteration follows all pages: a delayed retry may target an old Turn.
        for item in self.api.artifacts.list(run.session_id):
            meta=item.to_dict()
            if meta.get('session_id')!=run.session_id or meta.get('turn_id')!=run.turn_id or meta.get('path')!=run.expected_artifact_path:continue
            if meta.get('id') in seen:continue
            seen.add(meta.get('id'))
            if not run.environment_id:
                environment_id=meta.get('environment_id') or (env.get('id') if isinstance(env,dict) else None)
                if environment_id:service.update(run,environment_id=environment_id)
            if type(meta.get('size_bytes')) is not int or not 0<meta['size_bytes']<=MAX_OUTPUT:raise RequestError(413,'artifactTooLarge')
            data=bytearray()
            with self.api.artifacts.with_streaming_response.content(meta['id'],session_id=run.session_id) as response:
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data)>MAX_OUTPUT:raise RequestError(413,'artifactTooLarge')
            if len(data)!=meta['size_bytes']:raise RequestError(422,'artifactInvalid')
            result.append(service.cache_document(run,meta['id'],bytes(data),'agents',run.expected_artifact_path))
        return result
