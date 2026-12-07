import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import MagicMock
from uuid import uuid4
from mini_codex_backend.config import Settings
from mini_codex_backend.service import Service,RequestError
from mini_codex_backend.storage import Store
from mini_codex_backend.agents import Agents
from mini_codex_backend.documents import OUTPUT
from mini_codex_backend.csv_data import SALES,CSV_OUTPUT,rows,aggregate,preview
from test_documents import Immediate
from test_lab01 import wait_run

class ProgressTests(unittest.TestCase):
    def setup_run(self,home=None):
        s=Service(Settings(),Immediate(),Store(home) if home else None);cid=s.create()['id'];row=s.start(cid,'test',str(uuid4()))
        return s,wait_run(s,row['id'])

    def test_csv_decimal_refunds_bom_quoted_fields_and_invalid_input(self):
        expected='month,total_amount\n2026-01,1500.75\n2026-02,1900.00\n2026-03,1000.00\n'
        self.assertEqual(aggregate(SALES),expected)
        self.assertIn('2026-01,3001.50',aggregate([SALES,SALES]))
        self.assertEqual(aggregate('\ufeffdate,category,amount\n2026-01-01,"quoted, name",0.10\n2026-01-02,"two\nlines",0.20\n'),'month,total_amount\n2026-01,0.30\n')
        for invalid in ['date,amount\n2026-01-01,1\n','date,category,amount\n2026-02-30,x,1\n','date,category,amount\n2026-01-01,x,NaN\n','date,category,amount\n2026-01-01,x,=1+2\n','date,category,amount\n2026-01-01,x,1.001\n','date,category,amount\n2026-01-01,x,1,2\n']:
            with self.assertRaises(RequestError):rows(invalid)
        s,_=self.setup_run();a=s.stage_attachment('sales.CSV',SALES);self.assertEqual(a['size'],len(SALES.encode()))
        with self.assertRaises(RequestError):s.stage_attachment('bad.csv','wrong header')

    def test_csv_output_validation_preview_and_original_bytes(self):
        s,run=self.setup_run();body=aggregate(SALES).encode();meta=s.cache_document(run,'remote',body,'agents',CSV_OUTPUT)
        s.update(run,artifacts=[meta]);self.assertEqual(s.document_content(run.id,meta['id'])[1],body)
        self.assertEqual(meta['name'],'monthly-summary.csv');self.assertEqual(preview(body.decode())['rows'][1],['2026-02','1900.00'])
        for text in ['month,total_amount\n2026-01,=1+2\n','month,total_amount\n2026-01,1\n2026-01,2\n','month,total_amount\n2026-13,1\n']:
            with self.assertRaises(RequestError):s.cache_document(run,str(uuid4()),text.encode(),'agents',CSV_OUTPUT)
        with self.assertRaises(RequestError):s.cache_document(run,'wrong',body,'agents','/workspace/outputs/unapproved.csv')
        long='month,total_amount\n'+''.join(f'{2000+i//12}-{i%12+1:02},1.00\n'for i in range(101))
        self.assertEqual(len(preview(long)['rows']),100);self.assertTrue(preview(long)['truncated'])

    def test_three_maximum_csv_inputs_can_publish_all_distinct_months(self):
        # Every accepted input row can be a different month; output must span all files.
        def month(i):return f'{2000+i//12}-{i%12+1:02}'
        texts=['date,category,amount\n'+''.join(f'{month(i)}-01,x,1.00\n' for i in range(start,start+2048)) for start in (0,2048,4096)]
        s,run=self.setup_run()
        attachments=[s.stage_attachment(f'{i}.csv',text) for i,text in enumerate(texts)]
        self.assertEqual(len(s.prepare_attachments([a['id'] for a in attachments])),3)
        body=aggregate(texts).encode()
        meta=s.cache_document(run,'all-months',body,'agents',CSV_OUTPUT)
        s.update(run,artifacts=[meta])
        self.assertEqual(s.document_content(run.id,meta['id'])[1],body)
        self.assertEqual(preview(body.decode())['row_count'],6144)
        self.assertTrue(preview(body.decode())['truncated'])
        self.assertLess(len(body),262144)
        with self.assertRaises(RequestError):rows(body.decode()+f'{month(6144)},1.00\n',summary=True)

    def test_csv_target_is_per_run_and_email_can_follow_csv(self):
        s=Service(Settings(),Immediate());cid=s.create()['id'];csv=s.stage_attachment('a.csv',SALES)
        first=s.start(cid,'aggregate',str(uuid4()),attachment_ids=[csv['id']]);a=wait_run(s,first['id']);self.assertEqual(a.expected_artifact_path,CSV_OUTPUT)
        b=wait_run(s,s.start(cid,'revise',str(uuid4()))['id']);self.assertEqual(b.expected_artifact_path,CSV_OUTPUT)
        note=s.stage_attachment('note.md','write an email');c=wait_run(s,s.start(cid,'email',str(uuid4()),attachment_ids=[note['id']])['id'])
        self.assertEqual(c.expected_artifact_path,OUTPUT);self.assertEqual(a.expected_artifact_path,CSV_OUTPUT)
        agent=object.__new__(Agents);_,messages,_=agent.document_input(s,b,s.snapshot(cid)['runs'][:1])
        self.assertIn(CSV_OUTPUT,messages[0]['content'][0]['text']);self.assertIn('Decimal',messages[0]['content'][0]['text'])

    def test_duplicate_events_late_added_and_reasoning_never_pollute_timeline(self):
        s,run=self.setup_run();item={'type':'command_execution','id':'tool-1','turn_id':run.turn_id,'status':'in_progress','command':'python aggregate.py'}
        def event(kind,body,eid):return {'type':'agent.session.turn.item.'+kind,'item':body,'event_id':eid,'session_id':run.session_id,'turn_id':run.turn_id}
        added=event('added',item,'event-1');s.observe_progress(run,added);s.observe_progress(run,added)
        s.observe_progress(run,event('done',{**item,'status':'completed','exit_code':0,'output':'done'},'event-2'))
        s.observe_progress(run,event('added',item,'event-old'));self.assertEqual(len(run.events),1);self.assertEqual(run.events[0]['status'],'completed')
        s.observe_progress(run,{**added,'session_id':'foreign'});s.observe_progress(run,event('done',{**item,'turn_id':'foreign'},'foreign'))
        s.observe_progress(run,event('done',{'id':'reason','turn_id':run.turn_id,'type':'reasoning','status':'completed','summary':[{'text':'private'}]},'reason'))
        self.assertEqual(len(run.events),1);self.assertNotIn('private',json.dumps(run.events));self.assertEqual(run.events[0]['time_source'],'stream_receipt')

    def test_history_recovery_merges_and_orders_without_duplicate_or_fake_execution_time(self):
        s,run=self.setup_run();agent=object.__new__(Agents);agent.api=MagicMock()
        def tool(i,status='completed'):return {'type':'command_execution','id':str(i),'turn_id':run.turn_id,'status':status,'command':'python step'+str(i),'exit_code':1 if status=='failed' else 0}
        s.record_item(run,tool(2),'stream','e-2');agent.api.items.list.return_value=[tool(1,'failed'),tool(2)]
        agent.api.turns.retrieve.return_value.to_dict.return_value={'id':run.turn_id,'usage':{'input_tokens':10,'output_tokens':5,'total_tokens':15}}
        agent.collect_progress(s,run);self.assertEqual([e['item_id']for e in run.events],['1','2'])
        before=run.public().copy();agent.collect_progress(s,run);self.assertEqual(run.public(),before)
        self.assertEqual(run.events[0]['time_source'],'history_retrieval');self.assertEqual(run.events[1]['source'],'stream+history')
        self.assertEqual(run.events[0]['status'],'failed');self.assertEqual(run.status,'completed')
        self.assertEqual(run.activity_usage['values']['total_tokens'],15);self.assertEqual(run.activity_usage['source'],'turn.usage')
        agent.api.items.list.side_effect=OSError('secret-provider-error');agent.collect_progress(s,run)
        self.assertEqual(run.progress_state,'partial');self.assertNotIn('secret-provider-error',json.dumps(run.public()));self.assertEqual(len(run.events),2)

    def test_progress_limits_redaction_and_sqlite_restart(self):
        with tempfile.TemporaryDirectory() as home:
            s,run=self.setup_run(home)
            for i in range(201):s.record_item(run,{'type':'command_execution','id':str(i),'turn_id':run.turn_id,'status':'completed','command':'Bearer fake-token','output':'x'*5000},'fixture')
            self.assertEqual(len(run.events),200);self.assertTrue(run.progress_truncated)
            self.assertNotIn('fake-token',json.dumps(run.events));self.assertLess(len(run.events[0]['output']),4100)
            before=s.snapshot(run.conversation_id);s.store.close();restored=Service(Settings(),store=Store(home));restored.restore()
            self.assertEqual(restored.snapshot(run.conversation_id),before);restored.store.close()

    def test_legacy_progress_and_usage_are_not_invented(self):
        s,run=self.setup_run();self.assertEqual(run.events,[]);self.assertIsNone(run.activity_usage)
        for usage in [None,{'input_tokens':True,'total_tokens':-1},{'output_tokens':'5'}]:s.record_usage(run,usage,'turn.usage')
        self.assertIsNone(run.activity_usage)

    def test_terminal_unsuccessful_run_has_no_pending_artifact_and_old_rows_repair(self):
        s,run=self.setup_run();s.update(run,environment_type='openai_hosted',artifact_state='pending')
        s.update(run,status='cancelled');self.assertEqual(run.artifact_state,'not_requested');self.assertEqual(run.artifacts,[])
        s.update(run,artifact_state='pending');self.assertEqual(run.artifact_state,'pending')
        s.restore_documents();self.assertEqual(run.artifact_state,'not_requested');self.assertEqual(run.status,'cancelled')

    def test_interrupted_history_refresh_resumes_read_only_after_restart(self):
        class Collector(Immediate):
            calls=0
            def collect_progress(self,s,r):
                self.calls+=1;s.update(r,progress_state='reconciled')
        with tempfile.TemporaryDirectory() as home:
            s,run=self.setup_run(home);s.update(run,progress_state='refreshing');cid=run.conversation_id;rid=run.id;text=run.text;s.store.close()
            collector=Collector();restored=Service(Settings(),collector,Store(home));restored.restore();end=time.monotonic()+3
            while restored.get_run(rid).progress_state=='refreshing' and time.monotonic()<end:time.sleep(.01)
            self.assertEqual(collector.calls,1);self.assertEqual(restored.get_run(rid).progress_state,'reconciled');self.assertEqual(restored.get_run(rid).text,text);self.assertEqual(len(restored.snapshot(cid)['runs']),1);restored.store.close()

    def test_hosted_csv_artifact_filter_uses_expected_turn_and_path(self):
        s,run=self.setup_run();s.update(run,expected_artifact_path=CSV_OUTPUT);agent=object.__new__(Agents);agent.api=MagicMock()
        data=aggregate(SALES).encode()
        def artifact(path):
            item=MagicMock();item.to_dict.return_value={'id':path,'session_id':run.session_id,'turn_id':run.turn_id,'path':path,'size_bytes':len(data)};return item
        agent.api.artifacts.list.return_value=[artifact(OUTPUT),artifact(CSV_OUTPUT)]
        agent.api.artifacts.with_streaming_response.content.return_value.__enter__.return_value.iter_bytes.return_value=[data]
        result=agent.collect_artifacts(s,run);self.assertEqual(len(result),1);self.assertEqual(result[0]['path'],CSV_OUTPUT)

if __name__=='__main__':unittest.main()
