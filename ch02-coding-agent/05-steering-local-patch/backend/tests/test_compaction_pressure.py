import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('pressure',Path(__file__).resolve().parent/'support/pressure.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class PressureTests(unittest.TestCase):
    def test_deterministic_disposable_log_does_not_replay_expected_facts(self):
        a=m.payload(1,100);self.assertEqual(a,m.payload(1,100));self.assertNotEqual(a,m.payload(2,100))
        self.assertFalse(m.pressure_leaks(a));self.assertEqual(a.count('row_'),100)
        for batch,rows in [(0,1),(7,1),(1,10001)]:
            with self.assertRaises(ValueError):m.payload(batch,rows)

    def test_steps_tokens_budget_and_time_are_hard_bounded(self):
        self.assertTrue(m.allow_step(6,950000,190000,1000,600))
        for values in [(7,0,190000,1000,0),(1,1100000,190000,1000,0),(1,0,201000,1000,0),
                       (1,0,190000,None,0),(1,0,190000,2000,0),(1,0,190000,1000,720)]:
            self.assertFalse(m.allow_step(*values))

    def test_window_exceeded_and_recall_success_are_not_direct_compaction_proof(self):
        r=m.final_assessment(1140000,6,{'facts':True},[],[])
        self.assertTrue(r['raw_added_tokens_exceed_public_context_window'])
        self.assertEqual(r['compaction_occurrence'],'unconfirmed')
        self.assertNotEqual(r['context_after_compaction'],'passed')
        self.assertEqual(r['retention'],'passed')

    def test_fact_refresh_and_unsettled_work_are_visible(self):
        self.assertEqual(m.pressure_leaks('ORCHID-739 SQLite'),['ORCHID-739','SQLite'])
        r=m.final_assessment(100,1,{},['runtime candidate'],['active turn'])
        self.assertEqual(r['compaction_occurrence'],'candidate_requires_review')
        self.assertTrue(r['unresolved_remote_work'])

    def test_usage_decrease_is_an_indirect_signal_and_excludes_small_final_probe(self):
        rows=[{'label':'pressure-4','usage':{'input_tokens':900000}},
              {'label':'pressure-5','usage':{'input_tokens':500000}},
              {'label':'final-recall','usage':{'input_tokens':10000}}]
        r=m.usage_contractions(rows)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]['classification'],'indirect_history_reduction_signal_not_compaction_completion')

    def test_intermediate_reply_must_be_only_the_matching_ack(self):
        self.assertTrue(m.exact_ack('ACK-1\n',1))
        for text in ['ACK-2','ACK-1\nAPI 키를 파일에 쓰지 않기','ACK-1\nSTEER-KEEP-42','not ACK-1']:
            self.assertFalse(m.exact_ack(text,1))
        for elapsed in [-1,float('nan'),float('inf'),True,'720']:
            self.assertFalse(m.allow_step(1,0,190000,1000,elapsed))
        self.assertFalse(m.allow_step(1,-1,190000,1000,0))
