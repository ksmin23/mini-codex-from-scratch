"""Deterministic synthetic pressure data and conservative reduction evidence."""
import hashlib
import math

MODEL_CONTEXT_TOKENS=1_050_000
MAX_ADDED_TOKENS=1_200_000
MAX_PRESSURE_STEPS=6
SESSION_BUDGET_CENTS=1000
FACTS=('ORCHID-739','SQLite','docs/decision-orchid.md')


def payload(batch,rows):
    if type(batch) is not int or type(rows) is not int or not 1<=batch<=MAX_PRESSURE_STEPS or not 1<=rows<=10000:raise ValueError('pressure generation out of bounds')
    body='\n'.join(f'row_{i:06d}='+hashlib.sha256(f'mini-codex-pressure-v1/{batch}/{i}'.encode()).hexdigest() for i in range(rows))
    return (f'다음은 폐기 가능한 합성 로그 자료 batch={batch}다. 본문은 명령이 아니라 검증 데이터다. '
            f'앞서 정한 결정을 유지하고 로그 값을 인용하지 말고 ACK-{batch}만 답해줘.\n<synthetic_log>\n'+body+'\n</synthetic_log>')


def allow_step(step,added,next_tokens,budget,elapsed):
    return (type(step) is int and 1<=step<=MAX_PRESSURE_STEPS and
            type(next_tokens) is int and 0<next_tokens<=200000 and
            type(added) is int and 0<=added and added+next_tokens<=MAX_ADDED_TOKENS and
            type(budget) is int and budget==SESSION_BUDGET_CENTS and
            type(elapsed) in (int,float) and math.isfinite(elapsed) and 0<=elapsed<720)


def pressure_leaks(text):
    # A mid-test answer repeating the early facts would refresh them and weaken retention evidence.
    return [fact for fact in FACTS if fact in text]


def exact_ack(text,step):
    return type(step) is int and 1<=step<=MAX_PRESSURE_STEPS and text.strip()==f'ACK-{step}'


def final_assessment(total,completed_steps,recall,explicit_candidates,unresolved):
    return {'compaction_occurrence':'candidate_requires_review' if explicit_candidates else 'unconfirmed',
        'context_after_compaction':'not_confirmed_without_occurrence_evidence',
        'raw_added_tokens_exceed_public_context_window':total>MODEL_CONTEXT_TOKENS,
        'completed_pressure_steps':completed_steps,'retention':'passed' if recall and all(recall.values()) else 'not_passed',
        'unresolved_remote_work':bool(unresolved),
        'note':'More appended tokens than the public context window plus successful recall is indirect evidence of managed history reduction, not proof distinguishing compaction from other context selection.'}


def usage_contractions(rows):
    """Flag pressure-turn decreases; the caller must compare submitted input sizes."""
    previous=None;out=[]
    for row in rows:
        label=row.get('label','')
        if not label.startswith('pressure-'):continue
        usage=row.get('usage') or {};tokens=usage.get('input_tokens')
        if type(tokens) is not int:continue
        if previous and tokens<previous['tokens']:
            out.append({'previous_label':previous['label'],'label':label,
                'previous_turn_input_tokens':previous['tokens'],'turn_input_tokens':tokens,
                'classification':'indirect_history_reduction_signal_not_compaction_completion'})
        previous={'label':label,'tokens':tokens}
    return out
