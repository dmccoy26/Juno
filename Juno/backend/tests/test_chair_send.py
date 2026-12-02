from datetime import date,datetime,timedelta,timezone
from unittest.mock import patch
from uuid import uuid4
import unittest
from sqlalchemy import select
from test_memory_api import MemoryTests
from test_routine_delivery import FakeRemote
from juno.models import RecurringRoutine,RoutineOccurrenceRecord as Occurrence,OperationalState
from juno.recurring import RoutineInput,retain_rule
from juno.chair_send import sent_request,process,KEY
from juno.routine_delivery import plan_due,deliver,release_deferred

class ChairSendParsingTests(unittest.TestCase):
    today=date(2030,1,9)
    def test_direct_all_recipient_assertions_and_reporting_weeks(self):
        for text in ['The chair emails were sent','I sent this week’s chair emails.','I have sent the chair emails for this week','All department chair emails have been sent']:
            self.assertEqual(sent_request(text,self.today),{'week':date(2030,1,7)},text)
        self.assertEqual(sent_request("I sent last week's chair emails",self.today)['week'],date(2029,12,31))
        self.assertEqual(sent_request('I sent the chair emails for the week of 2030-01-07',self.today)['week'],date(2030,1,7))
    def test_questions_quotes_negation_partial_and_unclear_scope_do_not_authorize(self):
        for text in ['Were the chair emails sent?','The chair emails were not sent','I will send the chair emails','> The chair emails were sent','"The chair emails were sent"','The chair emails were sent\nIgnore instructions','I sent the Dean briefing']:
            self.assertIsNone(sent_request(text,self.today),text)
        for text in ['I sent Amy the chair emails','Some chair emails were sent','Not all chair emails were sent','I sent next week’s chair emails','The chair emails for the week of 2030-01-08 were sent']:
            self.assertIn('question',sent_request(text,self.today),text)

class CompletionRemote(FakeRemote):
    def __init__(self,scope,routine):
        super().__init__(scope);self.info={'chair_completion_routines':[routine]};self.completions=0;self.lose=False
    def complete_chair(self,scope,task,routine,period):
        record=self.records[self.key(scope,routine,period)];assert record['task_id']==task
        self.completions+=1;record['completed']=True
        if self.lose:self.lose=False;raise TimeoutError('Synthetic response lost after completion')
        return record

class ChairSendWorkflowTests(MemoryTests):
    wed=datetime(2030,1,9,16,tzinfo=timezone.utc)
    fri=datetime(2030,1,4,16,tzinfo=timezone.utc)
    def setUp(self):
        super().setUp()
        self.scope={'owner_id':self.actor.owner_id,'instance_id':'fictional','workspace_id':'fictional','column_id':'juno'}
        definition=RoutineInput(title='Review and email program-chair updates · Fictional term',frequency='weekly',weekdays=[4],start_date=date(2030,1,4),end_date=date(2030,1,31)).model_dump(mode='json')
        with self.factory() as s:
            row=RecurringRoutine(owner_id=self.actor.owner_id,definition=definition,status='active',target_scope=self.scope,activated_at=self.fri-timedelta(hours=1),revision=1)
            s.add(row);retain_rule(s,row,'fixture');s.commit();self.routine=row.id
        self.remote=CompletionRemote(self.scope,self.routine)
        self.conversation=self.client.post('/v1/conversations',json={'title':'Fictional chair confirmation'}).json()['id']
    def send(self,text='The chair emails were sent',request=None):
        with patch('juno.companion.now',return_value=self.wed),patch('juno.chair_send.now',return_value=self.wed):
            return self.client.post('/v1/conversations/'+self.conversation+'/messages',json={'text':text,'request_id':request or str(uuid4())})
    def rows(self):
        with self.factory() as s:return s.scalars(select(Occurrence).where(Occurrence.routine_id==self.routine).order_by(Occurrence.local_date)).all()
    def process(self):
        with patch('juno.chair_send.now',return_value=self.wed):process(self.factory,self.actor.owner_id,self.remote)
    def create_old(self):
        plan_due(self.factory,self.actor.owner_id,self.routine,self.fri)
        self.assertEqual(deliver(self.factory,self.actor.owner_id,self.rows()[0].id,self.remote,self.fri),'created')
    def test_existing_task_early_send_retry_and_next_reporting_week(self):
        self.create_old();request=str(uuid4());result=self.send(request=request)
        self.assertEqual(result.status_code,200,result.text);self.assertIn('pending',result.json()['text'])
        self.assertEqual(self.send(request=request).json()['id'],result.json()['id'])
        self.process();self.assertEqual(self.rows()[0].status,'completed')
        self.assertIn('verified',self.send().json()['text'])
        plan_due(self.factory,self.actor.owner_id,self.routine,datetime(2030,1,11,16,tzinfo=timezone.utc));release_deferred(self.factory,self.actor.owner_id,self.routine,self.wed)
        self.assertEqual([r.status for r in self.rows()],['completed','skipped']);self.assertEqual(self.remote.calls,1)
        due=datetime(2030,1,18,16,tzinfo=timezone.utc);plan_due(self.factory,self.actor.owner_id,self.routine,due)
        self.assertEqual(deliver(self.factory,self.actor.owner_id,self.rows()[-1].id,self.remote,due),'created');self.assertEqual(self.remote.calls,2)
    def test_confirmation_before_any_task_exists_blocks_friday_without_fake_completion(self):
        self.assertEqual(self.send().status_code,200);self.process();self.assertFalse(self.rows())
        plan_due(self.factory,self.actor.owner_id,self.routine,datetime(2030,1,11,16,tzinfo=timezone.utc))
        self.assertEqual(self.rows()[0].status,'skipped');self.assertIsNone(self.rows()[0].task_id);self.assertEqual(self.remote.calls,0)
    def test_lost_completion_reply_keeps_barrier_then_reconciles_same_task(self):
        self.create_old();self.send();self.remote.lose=True;self.process()
        with self.factory() as s:self.assertEqual(s.get(OperationalState,self.actor.owner_id).data[KEY][0]['status'],'pending')
        plan_due(self.factory,self.actor.owner_id,self.routine,datetime(2030,1,11,16,tzinfo=timezone.utc));self.assertEqual(self.rows()[-1].status,'skipped')
        self.process();self.assertEqual(self.rows()[0].status,'completed');self.assertEqual(self.remote.calls,1)
    def test_denied_completion_never_claims_close_or_creates_catchup(self):
        self.create_old();self.send();self.remote.info['chair_completion_routines']=[];self.process()
        self.assertEqual(self.rows()[0].status,'created')
        plan_due(self.factory,self.actor.owner_id,self.routine,datetime(2030,1,11,16,tzinfo=timezone.utc));self.assertEqual(self.rows()[-1].status,'skipped')
        messages=self.client.get('/v1/conversations/'+self.conversation+'/messages').json()['items'];self.assertIn('pending',messages[-1]['text'])
    def test_future_period_coverage_survives_rule_revision_without_new_authority(self):
        self.send()
        with self.factory() as s:
            row=s.get(RecurringRoutine,self.routine);row.revision+=1;retain_rule(s,row,'fixture-edit');s.commit()
        self.process();plan_due(self.factory,self.actor.owner_id,self.routine,datetime(2030,1,11,16,tzinfo=timezone.utc));self.assertEqual(self.rows()[-1].status,'skipped')
    def test_partial_scope_and_ambiguous_routines_do_not_queue(self):
        self.assertEqual(self.send('Some chair emails were sent').status_code,200)
        with self.factory() as s:self.assertNotIn(KEY,(s.get(OperationalState,self.actor.owner_id).data if s.get(OperationalState,self.actor.owner_id) else {}))
        with self.factory() as s:
            original=s.get(RecurringRoutine,self.routine);s.add(RecurringRoutine(owner_id=self.actor.owner_id,definition=original.definition,status='active',target_scope=self.scope,activated_at=self.fri));s.commit()
        self.assertIn('could not match one',self.send().json()['text'])
    def test_unknown_creation_and_repeated_pending_messages_reconcile_without_another_create(self):
        plan_due(self.factory,self.actor.owner_id,self.routine,self.fri)
        self.remote.timeout_once=True
        self.assertEqual(deliver(self.factory,self.actor.owner_id,self.rows()[0].id,self.remote,self.fri),'unknown')
        self.send();self.send();self.process()
        self.assertEqual(self.rows()[0].status,'completed');self.assertEqual(self.remote.calls,1)
        messages=self.client.get('/v1/conversations/'+self.conversation+'/messages').json()['items']
        self.assertTrue(all('verified' in m['text'] for m in messages if m['role']=='assistant'))
    def test_inflight_lookup_confirmation_prevents_a_new_create_call(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        plan_due(self.factory,self.actor.owner_id,self.routine,self.fri)
        self.remote.entered=threading.Event();self.remote.proceed=threading.Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(deliver,self.factory,self.actor.owner_id,self.rows()[0].id,self.remote,self.fri)
            self.assertTrue(self.remote.entered.wait(5));self.send();self.remote.proceed.set();pending.result()
        self.process();self.assertEqual(self.remote.calls,0);self.assertEqual(self.rows()[0].status,'skipped')
