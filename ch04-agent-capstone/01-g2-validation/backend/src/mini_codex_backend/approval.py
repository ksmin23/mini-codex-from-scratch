"""Approval policy evidence is separate from execution and per-action decisions."""
from threading import Thread
import sqlite3
from typing import NamedTuple

class ApprovalToken(NamedTuple):
    run_id: str
    generation: int
    session_id: str | None


class SettingsApplyError(Exception):
    pass

class ApprovalApplyError(SettingsApplyError):
    def __init__(self, code, uncertain=False):
        self.code, self.uncertain = code, uncertain


def review_parameter_error(exc):
    if getattr(exc,'status_code',None) not in (400,403,422):return False
    body=getattr(exc,'body',None)
    if isinstance(body,dict):
        error=body.get('error',body)
        if isinstance(error,dict) and error.get('param')=='review':return True
    return getattr(exc,'param',None)=='review'


MODES=('auto_review','none')

def state(row):
    if row.get('coding_task') is False and not row.get('skill'):return 'not_applicable',None
    if row.get('coding_task') is not True and not row.get('skill'):return 'unknown','approvalMissing'
    if row.get('settings_status')=='fixture':return 'unknown','approvalFixture'
    expected=row.get('approval_requested') or 'auto_review'
    evidence=row.get('approval_evidence') or {}
    if evidence:
        if evidence.get('run_id')==row['id'] and evidence.get('session_id')==row.get('session_id') and expected in MODES and evidence.get('review')==expected:return 'confirmed',None
        return 'unknown','approvalMissing'
    # Existing records contain the API-confirmed value, but no observation timestamp.
    if expected in MODES and row.get('approval_confirmed')==expected:return 'confirmed',None
    if row.get('approval_confirmed') is not None:return 'failed','approvalMismatch'
    check=row.get('approval_check') or {}
    if check.get('run_id')==row['id']:
        if check.get('state')=='failed':return ('failed',check.get('reason')) if check.get('preflight') else ('unknown','approvalMissing')
        if check.get('state')=='unknown':return 'unknown',check.get('reason')
    if row.get('status') in ('queued','running','cancelling') and row.get('approval_requested') in MODES and not row.get('error'):
        return 'pending',None
    return 'unknown','approvalEnded' if row.get('status') in ('completed','failed','cancelled') else 'approvalMissing'


class ApprovalService:
    def begin_approval(self,run):
        with self.changed:
            generation=run.approval_generation+1
            self.update(run,approval_generation=generation)
            return ApprovalToken(run.id,generation,run.session_id)

    def finish_approval(self,run,token,*,review=None,reason=None,preflight=False,failed=False):
        from .service import now
        with self.changed:
            rid,generation,sid=token
            if rid!=run.id or run.approval_generation!=generation or run.session_id!=sid:return False
            matches=run.approval_requested in MODES and review==run.approval_requested
            check={'run_id':run.id,'session_id':sid,'turn_id':run.turn_id,'generation':generation,
                   'checked_at':now(),'preflight':preflight or failed,'state':('failed' if failed else 'unknown') if reason else 'confirmed' if matches else 'failed',
                   'reason':reason or (None if matches else 'approvalMismatch'),'review':review}
            values={'approval_check':check}
            if preflight and not reason:
                # Do not erase a successful execution-time confirmation with a later lookup.
                if not run.approval_evidence and run.approval_confirmed!=run.approval_requested:
                    values['approval_confirmed']=review
                    if matches:values['approval_evidence']=check
            self.update(run,**values)
            return True

    def refresh_approval(self,rid):
        from .service import RequestError
        with self.changed:
            run=self.get_run(rid)
            if not (run.coding_task or run.skill) or not run.session_id or not self.runner:raise RequestError(409,'approvalLookupUnavailable')
            token=self.begin_approval(run)
        def work():
            self.runner.observe_approval(self,run,token=token)
        Thread(target=work,daemon=True).start()
        return run.public()


class ApprovalAgent:
    def observe_approval(self,service,run,*,token=None,preflight=False,data=None):
        token=token or service.begin_approval(run)
        try:
            data=data if data is not None else self.api.retrieve(token.session_id).to_dict()
        except sqlite3.Error:raise
        except Exception:
            service.finish_approval(run,token,reason='approvalLookupFailed')
            return None
        review=data.get('review','none')
        # Only predefined safe values cross into persistent UI evidence.
        review=review if review in ('auto_review','none') else 'unknown'
        if preflight and data.get('status')!='idle':
            service.finish_approval(run,token,reason='approvalBusy');return None
        if not service.finish_approval(run,token,review=review,preflight=preflight):return None
        return review
