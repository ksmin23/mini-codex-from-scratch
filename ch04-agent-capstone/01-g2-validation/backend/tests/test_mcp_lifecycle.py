"""No-network reproduction of MCP confirmation and cancellation ordering."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock, patch
from uuid import uuid4
from mini_codex_backend.agents import Agents
from mini_codex_backend.config import Settings
from mini_codex_backend.mcp import registration, URL, SEARCH, tools
from mini_codex_backend.service import Service
from mini_codex_backend.storage import Store

class MCPLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.s=Service(Settings(mcp_servers=registration({'openai_docs':{'url':URL,'enabled_tools':[SEARCH]}})),store=Store(Path(self.tmp.name)/'db'))
        self.addCleanup(self.s.store.close)
        cid=self.s.create()['id']
        with patch('mini_codex_backend.service.Thread'):
            self.r=self.s.get_run(self.s.start(cid,'question',str(uuid4()),mcp_ids=['openai_docs'])['id'])
        self.a=object.__new__(Agents); self.a.api=MagicMock()
        self.a.document_input=Mock(return_value=(None,[{'role':'user','content':[]}],{'type':'none'}))
        self.a.collect_progress=Mock(); self.a.reconcile_steering=Mock(); self.a.recover=Mock(return_value='completed')
        self.a.api.create.return_value=SimpleNamespace(id='s')
        self.a.api.retrieve.return_value=SimpleNamespace(to_dict=lambda:{'id':'s','status':'idle','spend_control':{'limit':100},'agent':{'model':self.r.settings['model'],'service_tier':'auto','reasoning':{},'compaction':{'async':True},'tools':tools(self.r)}})
        self.a.api.turns.list.return_value=[]
        self.a.api.stream.return_value.__enter__=Mock(return_value=iter([]))
        self.a.api.stream.return_value.__exit__=Mock(return_value=False)

    def event_data(self):
        return self.a.api.retrieve.return_value.to_dict()

    def prepare_created_run(self):
        self.s.update(self.r,session_id='s',submission_state='submitting')
        self.s.set_budget(self.r,created_by_run=True)

    def test_none_creation_includes_input_and_uses_creation_event(self):
        data=self.event_data()
        events=[SimpleNamespace(to_dict=lambda:{'type':'agent.session.created','event_id':'created','session':data}),
                SimpleNamespace(to_dict=lambda:{'type':'agent.session.turn.completed','event_id':'done','session_id':'s','turn_id':'t'})]
        self.a.api.create.return_value=MagicMock()
        self.a.api.create.return_value.__enter__.return_value=iter(events)
        self.a.run(self.s,self.r)
        self.assertTrue(self.a.api.create.call_args.kwargs['input'])
        self.assertTrue(self.a.api.create.call_args.kwargs['stream'])
        self.a.api.retrieve.assert_not_called();self.a.api.stream.assert_not_called()
        self.assertEqual(self.r.mcp['confirmation_source'],'creation_event')
        self.assertEqual(self.r.mcp['status'],'confirmed')
        self.assertEqual(self.r.budget['input_keys'],[self.r.id])

    def test_full_event_confirmation_does_not_lookup_again(self):
        self.prepare_created_run()
        self.a.confirm_created_settings(self.s,self.r,self.event_data())
        self.a.api.retrieve.assert_not_called()
        self.assertEqual(self.r.settings_status,'confirmed')

    def test_missing_event_fields_falls_back_to_bounded_lookup(self):
        self.prepare_created_run()
        self.a.confirm_created_settings(self.s,self.r,{'id':'s'})
        self.a.api.retrieve.assert_called_once_with('s',timeout=5)
        self.assertEqual(self.r.mcp['status'],'confirmed')
        self.assertEqual(self.r.mcp['confirmation_source'],'retrieve')

    def test_wrong_session_event_cannot_confirm_configuration(self):
        self.prepare_created_run();data=self.event_data();data['id']='different'
        self.a.api.retrieve.side_effect=TimeoutError('secret-sentinel')
        self.a.confirm_created_settings(self.s,self.r,data)
        self.assertTrue(self.r.cancel_requested)
        self.assertEqual(self.r.mcp['confirmation_error'],{'kind':'timeout'})
        self.assertNotIn('secret-sentinel',str(self.r.public()))

    def test_event_mismatch_cancels_without_retry(self):
        self.prepare_created_run();data=self.event_data();data['agent']['tools']=[]
        self.a.confirm_created_settings(self.s,self.r,data)
        self.assertTrue(self.r.cancel_requested)
        self.assertEqual(self.r.mcp['confirmation_reason'],'mcp_mismatch')
        self.a.api.retrieve.assert_not_called()
        self.a.api.create.assert_not_called();self.a.api.stream.assert_not_called()

    def test_api_400_is_not_retried_or_changed_to_hosted(self):
        import httpx2
        from openai import BadRequestError
        self.a.api.create.side_effect=BadRequestError('synthetic',response=httpx2.Response(400,request=httpx2.Request('POST','https://api.openai.com/v1/agents/sessions')),body={})
        self.a.run(self.s,self.r)
        self.assertEqual(self.r.status,'failed')
        self.a.api.create.assert_called_once()
        self.assertEqual(self.a.api.create.call_args.kwargs['environment'],{'type':'none'})
        self.a.api.stream.assert_not_called()

    def test_cancel_resolves_turn_before_stream_delivers_turn_id(self):
        self.s.update(self.r,session_id='s',submission_state='submitting')
        self.a.api.turns.list.return_value=[SimpleNamespace(id='t',subagent_id=None,status='running')]
        self.assertTrue(self.a.send_cancel(self.r))
        # Discovery does not manufacture a persisted stream Turn binding.
        self.assertIsNone(self.r.turn_id)
        self.a.api.events.create.assert_called_once()


    def test_cancel_network_operations_have_short_deadlines(self):
        self.s.update(self.r,session_id='s',turn_id='t')
        self.a.api.turns.list.return_value=[SimpleNamespace(id='t',subagent_id=None,status='running')]
        self.a.send_cancel(self.r)
        self.assertEqual(self.a.api.turns.list.call_args.kwargs.get('timeout'),5)
        self.assertEqual(self.a.api.events.create.call_args.kwargs.get('timeout'),5)


    def test_cancel_never_targets_baseline_or_ambiguous_work(self):
        self.s.update(self.r,session_id='s',submission_state='submitting',baseline_turn_ids=['old'])
        row=lambda tid:SimpleNamespace(id=tid,subagent_id=None,status='running')
        for turns in ([row('old')],[row('new'),row('other')],[]):
            with self.subTest(turns=turns):
                self.a.api.turns.list.return_value=turns
                self.assertFalse(self.a.send_cancel(self.r))
                self.a.api.events.create.assert_not_called()


    def test_idle_preparation_cannot_cancel_unrelated_work(self):
        self.s.update(self.r,session_id='s',submission_state='prepared')
        self.a.api.turns.list.return_value=[SimpleNamespace(id='t',subagent_id=None,status='running')]
        self.assertFalse(self.a.send_cancel(self.r))
        self.a.api.events.create.assert_not_called()


    def test_budget_stop_dispatches_cancel_before_optional_usage_reads(self):
        self.s.runner=self.a
        self.s.update(self.r,session_id='s',turn_id='t',status='running')
        self.s.request_budget_stop(self.r,'budgetRunTime')
        order=[]
        self.a.send_cancel=Mock(side_effect=lambda run:order.append('cancel')or True)
        def slow_read(*args,**kw):
            order.append('read')
            raise TimeoutError()
        self.a.api.retrieve.side_effect=slow_read
        self.a.reconcile=Mock()
        self.s.poll_budget(self.r)
        self.assertEqual(order[0],'cancel')
        self.assertEqual(self.r.budget['cancel_state'],'request_accepted')


    def test_safe_confirmation_diagnostics(self):
        from mini_codex_backend.mcp import confirmation_error
        error=TimeoutError('Bearer secret-sentinel')
        self.assertEqual(confirmation_error(error),{'kind':'timeout'})
        error=RuntimeError('secret-sentinel');error.status_code=503
        self.assertEqual(confirmation_error(error),{'kind':'http_error','http_status':503})
        self.assertNotIn('secret-sentinel',str(confirmation_error(error)))


    def test_locked_sdk_parses_observed_mcp_shape_without_false_mismatch(self):
        # Whitelisted shape observed in remote-final.json; no API or credentials.
        import httpx2
        from openai import OpenAI
        payload=self.a.api.retrieve.return_value.to_dict()
        payload['agent']['tools'][0].update(credential_id=None,request_metadata={})
        payload['agent']['reasoning']={'effort':'medium','summary':None}
        payload['spend_control']['consumed']=None
        def respond(request):
            self.assertEqual(request.method,'GET')
            self.assertEqual(request.extensions['timeout']['read'],5)
            return httpx2.Response(200,json=payload)
        with OpenAI(api_key='synthetic-not-a-key',max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(respond)))as client:
            self.a.api=client.beta.agents.sessions
            self.s.update(self.r,session_id='s')
            self.s.set_budget(self.r,created_by_run=True)
            self.assertTrue(self.a.confirm_settings(self.s,self.r,require_idle=True))
            self.assertEqual(self.r.mcp['status'],'confirmed')


    def test_cancel_receipt_never_turns_remote_completion_into_cancelled(self):
        self.s.update(self.r,session_id='s',turn_id='t',cancel_requested=True)
        self.a.send_cancel=Mock(return_value=True)
        self.a.cancel(self.s,self.r)
        self.assertEqual(self.r.budget['cancel_state'],'request_accepted')
        self.assertEqual(self.r.status,'completed')
        self.a.api.create.assert_not_called();self.a.api.stream.assert_not_called()


    def test_cancel_reconciles_even_before_stream_turn_id(self):
        self.s.update(self.r,session_id='s',submission_state='submitting')
        self.a.send_cancel=Mock(return_value=True)
        self.a.reconcile=Mock()
        self.a.cancel(self.s,self.r)
        self.a.reconcile.assert_called_once_with(self.s,self.r)
        self.assertEqual(self.r.budget['cancel_state'],'request_accepted')


    def test_known_terminal_stream_is_saved_before_optional_history_lookup(self):
        data=self.event_data()
        events=[SimpleNamespace(to_dict=lambda:{'type':'agent.session.created','event_id':'created','session':data}),
                SimpleNamespace(to_dict=lambda:{'type':'agent.session.turn.cancelled','event_id':'done','session_id':'s','turn_id':'t'})]
        self.a.api.create.return_value=MagicMock();self.a.api.create.return_value.__enter__.return_value=iter(events)
        self.a.collect_progress=Mock(side_effect=lambda service,run:self.assertEqual(run.status,'cancelled'))
        self.a.execute(self.s,self.r)

    def test_budget_deadline_cannot_erase_known_cancel_receipt(self):
        self.s.update(self.r,session_id='s',turn_id='t',status='cancelling')
        self.s.set_budget(self.r,cancel_state='request_accepted')
        self.s.request_budget_stop(self.r,'budgetRunTime')
        self.assertEqual(self.r.budget['cancel_state'],'request_accepted')

    def test_usage_read_is_independent_of_failed_session_lookup(self):
        self.s.runner=self.a
        self.s.update(self.r,session_id='s',turn_id='t',status='running')
        self.a.api.retrieve.side_effect=TimeoutError()
        self.a.api.turns.retrieve.return_value.to_dict.return_value={'usage':{'total_tokens':123}}
        self.s.poll_budget(self.r)
        self.assertEqual(self.r.budget['run_tokens'],123)

    def test_missing_requested_reasoning_uses_lookup_instead_of_false_mismatch(self):
        self.prepare_created_run()
        self.s.update(self.r,settings={**self.r.settings,'model_reasoning_effort':'high'})
        event=self.event_data();event['agent'].pop('reasoning')
        observed=self.event_data();observed['agent']['reasoning']={'effort':'high'}
        self.a.api.retrieve.return_value.to_dict=lambda:observed
        self.a.confirm_created_settings(self.s,self.r,event)
        self.a.api.retrieve.assert_called_once_with('s',timeout=5)
        self.assertEqual(self.r.mcp['status'],'confirmed')
        self.assertFalse(self.r.cancel_requested)

    def test_model_mismatch_has_configuration_diagnostic_not_lookup_failure(self):
        self.prepare_created_run();event=self.event_data();event['agent']['model']='other'
        self.a.confirm_created_settings(self.s,self.r,event)
        self.assertTrue(self.r.cancel_requested)
        self.assertEqual(self.r.mcp['confirmation_reason'],'settings_mismatch')
        self.assertEqual(self.r.mcp['confirmation_error']['kind'],'configuration_mismatch')
        self.a.api.retrieve.assert_not_called()

    def test_recovery_retains_known_terminal_when_optional_items_read_fails(self):
        self.prepare_created_run()
        self.a.api.turns.list.return_value=[SimpleNamespace(id='t',subagent_id=None,status='cancelled')]
        self.a.api.items.list.side_effect=TimeoutError()
        result=Agents.recover(self.a,self.s,self.r,set())
        self.assertEqual(result,'cancelled')
        self.assertEqual(self.r.status,'cancelled')
        self.assertEqual(self.r.progress_state,'unavailable')

    def test_recheck_retains_new_terminal_observation_on_items_failure(self):
        self.prepare_created_run()
        self.a.api.turns.list.return_value=[SimpleNamespace(id='t',subagent_id=None,status='cancelled')]
        self.a.api.items.list.side_effect=TimeoutError()
        Agents.reconcile(self.a,self.s,self.r)
        self.assertEqual(self.r.status,'cancelled')
        self.assertEqual(self.r.last_confirmed_status,'cancelled')
        self.assertEqual(self.r.progress_state,'unavailable')
