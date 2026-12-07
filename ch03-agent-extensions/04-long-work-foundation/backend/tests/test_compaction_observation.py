"""Guard against calling recall success proof of server-side compaction."""
import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('compaction_observation',Path(__file__).resolve().parent/'support/observation.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def trace(name='chat gpt-6-astra',tid='t1',complete='complete'):
    return {'id':tid,'session_id':'s1','otlp':{'resourceSpans':[{'scopeSpans':[{'spans':[{
        'name':name,'traceId':'trace1','spanId':'span1','status':{'code':1},'attributes':[
            {'key':'gen_ai.input.messages','value':{'stringValue':'[{"role":"user","parts":[{"type":"text","content":"SECRET_TEST_VALUE compaction completed"}]}]'}},
            {'key':'gen_ai.output.messages','value':{'stringValue':'SECRET_TEST_REASONING'}},
            {'key':'openai.managed_agents.trace.completeness','value':{'stringValue':'{"status":"'+complete+'"}'}}]}]}]}]}}


class ObservationTests(unittest.TestCase):
    def test_successful_recall_and_complete_trace_do_not_prove_compaction(self):
        audit=m.TraceAudit('s1',['t1']);audit.add(trace());r=audit.report()
        self.assertTrue(r['all_expected_traces_published']);self.assertEqual(r['candidate_count'],0)
        v=m.verdict({'all_facts':True},r)
        self.assertEqual(v['outcome'],'inconclusive');self.assertEqual(v['compaction_occurrence'],'unconfirmed')
        self.assertNotEqual(v['context_after_compaction'],'passed')
        self.assertEqual(m.verdict({},r)['same_session_retention'],'skipped')

    def test_compaction_name_is_only_a_candidate_not_a_completion_contract(self):
        audit=m.TraceAudit('s1',['t1']);audit.add(trace(name='compaction'))
        r=audit.report();self.assertEqual(r['candidate_count'],1)
        self.assertEqual(m.verdict({'recall':True},r)['compaction_occurrence'],'unconfirmed')

    def test_late_missing_incomplete_traces_are_not_evidence_of_absence(self):
        audit=m.TraceAudit('s1',['t1','t2']);audit.add(trace(complete='partial'))
        self.assertEqual(audit.report()['missing_turn_ids'],['t2'])
        self.assertFalse(audit.report()['trace_completeness']['t1'])
        self.assertEqual(m.verdict({},audit.report())['compaction_occurrence'],'unconfirmed')

    def test_repeated_trace_is_deduplicated_and_wrong_session_rejected(self):
        audit=m.TraceAudit('s1',['t1']);row=trace();audit.add(row);audit.add(row)
        row['session_id']='unrelated';audit.add(row)
        self.assertEqual(audit.report()['span_count'],1);self.assertEqual(audit.report()['rejected_traces'],1)

    def test_payloads_and_reasoning_are_not_saved_or_matched_as_evidence(self):
        import json
        audit=m.TraceAudit('s1',['t1']);audit.add(trace())
        report=json.dumps(audit.report())
        self.assertNotIn('SECRET_TEST',report);self.assertNotIn('compaction completed',report)
        self.assertEqual(audit.report()['candidate_count'],0)

    def test_structured_recall_rejects_reversed_constraint_and_wrong_identity(self):
        import json
        row={'project_id':'ORCHID-739','storage_decision':'SQLite 원문 보관','security_constraint':'API 키를 파일에 쓰지 않기','reference_path':'docs/decision-orchid.md'}
        text=json.dumps(row,ensure_ascii=False)+'\nSTEER-KEEP-42'
        self.assertTrue(all(m.retention(text).values()))
        row['project_id']='WRONG';row['security_constraint']='API 키를 파일에 저장하기'
        r=m.retention(json.dumps(row,ensure_ascii=False)+'\nSTEER-KEEP-42')
        self.assertFalse(r['project_id']);self.assertFalse(r['security_constraint'])
        row['storage_decision']='SQLite 원문 삭제';row['security_constraint']='API 키를 파일에 쓰지 않아도 됨'
        r=m.retention(json.dumps(row,ensure_ascii=False)+'\nSTEER-KEEP-42')
        self.assertFalse(r['storage_decision']);self.assertFalse(r['security_constraint'])
        self.assertFalse(m.retention('ORCHID-739 SQLite API docs/decision-orchid.md STEER-KEEP-42')['json_schema'])

    def test_partial_or_malformed_otlp_never_crashes_or_becomes_proof(self):
        audit=m.TraceAudit('s1',['t1'])
        for row in [None,{'id':[]}, {'id':'t1','session_id':'s1','otlp':None},
                    {'id':'t1','session_id':'s1','otlp':{'resourceSpans':[None,{'scopeSpans':[None,{'spans':[None,{'name':None,'spanId':[],'attributes':None}]}]}]}}]:
            audit.add(row)
        self.assertEqual(audit.report()['span_count'],0)
        self.assertEqual(m.verdict({'recall':True},audit.report())['outcome'],'inconclusive')

    def test_recall_rejects_extra_prose_multiple_objects_and_duplicate_keys(self):
        import json
        obj={'project_id':'ORCHID-739','storage_decision':'SQLite 원문 보관','security_constraint':'API 키를 파일에 쓰지 않기','reference_path':'docs/decision-orchid.md'}
        body=json.dumps(obj,ensure_ascii=False)
        for extra in [body+'\n실제로는 API 키를 파일에 저장한다.',body+'\n'+body,
                      body.replace('"project_id":','"project_id":"WRONG","project_id":',1)]:
            self.assertFalse(m.retention(extra+'\nSTEER-KEEP-42')['json_schema'])
        self.assertTrue(all(m.retention('```json\n'+body+'\n```\nSTEER-KEEP-42').values()))
        self.assertFalse(m.retention(body+'\nNOT-STEER-KEEP-42')['steering_sentinel'])
