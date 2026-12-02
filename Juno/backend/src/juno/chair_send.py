"""Direct owner sent-confirmations, durable per-week coverage, scoped completion.

No model or saved-source text authorizes an action. The native host supplies its
separate managed credential. Coverage is committed before any remote mutation.
"""
from datetime import date, timedelta
import re
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy import select
from .models import OperationalState, RecurringRoutine, RoutineOccurrenceRecord as Occurrence, Message, now
from .operations import saved
from .recurring import RoutineInput, matches

KEY = 'chair_send_confirmations'
TITLE = 'review and email program-chair updates'


def sent_request(text, today):
    if '\n' in text or '?' in text or text.lstrip().startswith(('"','“','>','`')):return None
    value=text.strip().rstrip('.!').strip()
    match=re.fullmatch(r"(?:(?:i(?: have|’ve|'ve)?|we(?: have|’ve|'ve)?) (?:sent|emailed) (?P<a>.*?)|(?P<b>.*?) (?:have been|were|are) sent)",value,re.I)
    if not match:return None
    scope=match['a'] or match['b']
    scope=re.sub(r'\b(?:the|all|my|department|program)\b','',scope,flags=re.I)
    scope=' '.join(scope.split()).casefold().replace('’',"'")
    if not re.search(r'\bchair(?:s|\'s|s\')?\s+(?:emails|updates)\b',scope):return None
    # Other audiences, partial recipient lists, or ambiguous dates need a review.
    period=re.sub(r"\bchair(?:s|\'s|s\')?\s+(?:emails|updates)\b",'',scope).strip()
    period=re.sub(r'^(?:for\s+)?', '',period).strip()
    week=today-timedelta(days=today.weekday())
    if period in ('',"this week","this week's"):pass
    elif period in ('last week',"last week's"):week-=timedelta(days=7)
    else:
        m=re.fullmatch(r'(?:week of|week starting) (\d{4}-\d{2}-\d{2})',period)
        try:
            if not m:raise ValueError()
            week=date.fromisoformat(m[1])
            if week.weekday()!=0 or week>today:raise ValueError()
        except ValueError:return {'question':'Which reporting week and chair emails were sent? Use “I sent the chair emails for the week of YYYY-MM-DD.” No task was changed.'}
    return {'week':week}


def write_state(session, owner, row, data):
    if row is None:row=OperationalState(owner_id=owner);session.add(row)
    row.data=data;row.revision=(row.revision or 0)+1;row.updated_at=now()


def covered(session, owner, routine, revision, day):
    _,data=saved(session,owner)
    return any(j['routine_id']==routine and str(day)<=j['through']
               for j in data.get(KEY,[]))


def status_text(job):
    week=job['week']
    if job['status']=='completed':
        count=len(job.get('verified_tasks',[]))
        result=f'Matching task completion was verified for {count} task(s), including any linked Smartsheet rows.' if count else 'This reporting week is covered without creating a new task.'
        return f'Recorded the chair emails as sent for the week of {week}. '+result+' Missed catch-up copies through that reporting week are suppressed. Future reporting weeks keep their approved schedule.'
    return f'Recorded the chair emails as sent for the week of {week}. Matching task completion is pending on the work Mac; I have not claimed the task is closed yet. Catch-up copies through that reporting week are blocked. '+job.get('notice','Keep the work Mac running so Juno can finish the scoped readback.')


def queue(session, owner, request, text, message_id=None):
    if 'question' in request:return request['question']
    week=request['week'];through=week+timedelta(days=4)
    choices=[]
    for row in session.scalars(select(RecurringRoutine).where(RecurringRoutine.owner_id==owner,RecurringRoutine.status=='active')):
        rule=RoutineInput.model_validate(row.definition)
        if (rule.title.casefold().startswith(TITLE) and rule.frequency=='weekly' and rule.weekdays==[4]
            and rule.missed_policy=='latest' and rule.overlap_policy=='wait' and matches(rule,through) and row.target_scope):choices.append(row)
    if len(choices)!=1:return 'I could not match one active, approved Friday chair-email routine for that reporting week. Review Recurring tasks and confirm the week. No task or schedule was changed.'
    routine=choices[0];row,data=saved(session,owner);jobs=data.get(KEY,[])
    ident=str(uuid5(NAMESPACE_URL,f'juno:chair-sent:{owner}:{routine.id}:{week}'))
    existing=next((j for j in jobs if j['id']==ident),None)
    if existing:
        if message_id and existing['status']!='completed':
            existing['message_ids']=list(dict.fromkeys([*existing.get('message_ids',[]),*([existing['message_id']] if existing.get('message_id') else []),message_id]))
            write_state(session,owner,row,data)
        return status_text(existing)
    if len(jobs)>=1000:return 'The sent-confirmation history needs review before another task can be queued. Existing confirmations and tasks were preserved.'
    job={'id':ident,'routine_id':routine.id,'rule_revision':routine.revision,'scope':routine.target_scope,
         'week':str(week),'through':str(through),'reported_at':now().isoformat(),'text':text,
         'message_id':message_id,'status':'pending','notice':''}
    data[KEY]=[*jobs,job];write_state(session,owner,row,data)
    return status_text(job)


def process(factory, owner, writer):
    """Serialize retries under the owner lock; source writes remain idempotent.

    Unknown create outcomes are looked up first. An in-flight create must settle
    before a sent confirmation is considered fully reconciled.
    """
    from sqlalchemy import text
    from .routine_writer import WriteConflict
    with factory() as session:
        session.execute(text('SELECT id FROM owners WHERE id=:owner FOR UPDATE'),{'owner':owner})
        state,data=saved(session,owner);changed=False;completed_count=0
        for job in data.get(KEY,[]):
            if job['status']=='completed':continue
            changed=True
            routine=session.get(RecurringRoutine,job['routine_id'])
            try:
                if not routine or routine.owner_id!=owner or routine.revision!=job['rule_revision'] or routine.target_scope!=job['scope']:
                    raise ValueError('The routine changed; review the retained sent confirmation.')
                if job['routine_id'] not in writer.info.get('chair_completion_routines',[]):
                    raise PermissionError('Enable completion for this approved chair-email routine in TaskDock Settings → Juno.')
                rows=session.scalars(select(Occurrence).where(Occurrence.owner_id==owner,Occurrence.routine_id==routine.id,
                    Occurrence.rule_revision==job['rule_revision'],Occurrence.local_date<=date.fromisoformat(job['through'])).order_by(Occurrence.local_date).with_for_update()).all()
                waiting=False
                for occurrence in rows:
                    if occurrence.status in {'cancelled','skipped'}:continue
                    was_completed=occurrence.status=='completed'
                    if was_completed and occurrence.local_date<date.fromisoformat(job['week']):continue
                    if occurrence.target_scope!=job['scope']:raise ValueError('An occurrence belongs to a different TaskDock scope; review it.')
                    if occurrence.lease_expires and occurrence.lease_expires>now():waiting=True;continue
                    writer.payload=occurrence.payload;writer.known_task=occurrence.task_id
                    remote=writer.lookup(occurrence.target_scope,occurrence.operation_id,routine.id,occurrence.period_key)
                    if remote.state=='found':
                        receipt=remote.receipt or {}
                        if receipt.get('deleted'):raise ValueError('The linked task was removed; Juno will not recreate it.')
                        if was_completed and not receipt.get('completed'):raise ValueError('The matching task was reopened. Review it before completing again.')
                        task=receipt['task_id']
                        writer.complete_chair(occurrence.target_scope,task,routine.id,occurrence.period_key)
                        job['verified_tasks']=list(dict.fromkeys([*job.get('verified_tasks',[]),task]))
                        occurrence.task_id=task;occurrence.status='completed'
                        occurrence.reason='Owner confirmed chair emails sent for week '+job['week']+'; scoped TaskDock/source completion verified.'
                    elif remote.state in {'absent','retryable'} and occurrence.task_id is None:
                        occurrence.status='skipped';occurrence.reason='Owner confirmed chair emails sent for week '+job['week']+'; no catch-up task created.'
                    else:waiting=True;continue
                    occurrence.updated_at=now();occurrence.lease_id=None;occurrence.lease_expires=None
                job['status']='pending' if waiting else 'completed'
                job['notice']='A prior delivery is still being reconciled.' if waiting else ''
            except (PermissionError,ValueError,RuntimeError,TimeoutError,KeyError,WriteConflict) as error:
                # Preserve the barrier and source receipt; never claim a successful close.
                job['status']='pending';job['notice']=str(error) if isinstance(error,(PermissionError,ValueError)) else 'TaskDock completion is unconfirmed. I will check the same linked task before retrying.'
            if job['status']=='completed':completed_count+=1
            from .models import Conversation
            for message_id in set(job.get('message_ids',[])+([job['message_id']] if job.get('message_id') else [])):
                message=session.scalar(select(Message).join(Conversation,Conversation.id==Message.conversation_id).where(Message.id==message_id,Conversation.owner_id==owner,Message.role=='assistant'))
                if message is not None:message.text=status_text(job)
        if changed:write_state(session,owner,state,data);session.commit()
        return {'completed':completed_count, 'pending':sum(j['status']!='completed' for j in data.get(KEY,[]))}
