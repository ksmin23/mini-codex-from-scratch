import { useId, useRef, useState } from 'react';
import type en from '../i18n/locales/en.json';
import { menuKeys, useDismiss } from './ux';
export type Options = { model: string; model_reasoning_effort: string | null; service_tier: string };
export type Capabilities = Record<string, { reasoning_efforts: (string | null)[]; service_tiers: string[] }>;
const modelName = (id: string) => id === 'gpt-6.1-sol' ? 'GPT-6.1 Sol' : id === 'gpt-6-astra' ? 'GPT-6 Astra' : id;
export function ExecutionOptions({ t, value, capabilities, disabled, onChange }: {
  t: typeof en; value: Options | null; capabilities: Capabilities; disabled: boolean; onChange: (value: Options) => void;
}) {
  const description = useId();
  const [open, setOpen] = useState(false); const [models, setModels] = useState(false);
  const anchor = useRef<HTMLDivElement>(null); const trigger = useRef<HTMLButtonElement>(null); const modelTrigger = useRef<HTMLButtonElement>(null);
  const close = () => { setModels(false); setOpen(false); trigger.current?.focus(); };
  useDismiss(open, anchor, close);
  const allowed = value && capabilities[value.model];
  const efforts = (allowed?.reasoning_efforts || []).filter((e): e is string => e !== null);
  const effort = value?.model_reasoning_effort;
  const effortLabel = effort ? effort[0].toUpperCase() + effort.slice(1) : t.modelDefault;
  const speed = (tier: string) => tier === 'fast' ? t.speedFast : tier === 'default' ? t.speedStandard : t.speedAuto;
  return <div className="options-anchor" ref={anchor}>
    <button type="button" ref={trigger} className="options-trigger" aria-label={t.executionOptions} aria-describedby={description} title={value ? `${modelName(value.model)} · ${effortLabel} · ${speed(value.service_tier)}` : t.executionOptions} aria-expanded={open} aria-haspopup="dialog"
      disabled={disabled || !value} onClick={() => setOpen(x => !x)}>
      <span className="sr-only" id={description}>{value ? `${modelName(value.model)} · ${effortLabel} · ${speed(value.service_tier)}` : t.model}</span>
      {value?.service_tier === 'fast' && <span aria-hidden="true">ϟ </span>}{value ? modelName(value.model) : t.model} <span>{effortLabel} · {speed(value?.service_tier || 'auto')}</span> ⌄
    </button>
    {open && value && <div className="options-popover" role="dialog" aria-label={t.executionOptions}>
      <div className="popover-heading"><h3>{t.executionOptions}</h3><button type="button" className="icon-button" aria-label={t.close} onClick={close}>×</button></div>
      <div className="model-picker"><button type="button" ref={modelTrigger} className="model-trigger" disabled={disabled} aria-label={t.model} aria-expanded={models} aria-haspopup="menu" autoFocus onClick={() => setModels(x => !x)}>{modelName(value.model)} <span>›</span></button>
        {models && <div role="menu" aria-label={t.model} className="model-menu" onKeyDown={e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); setModels(false); modelTrigger.current?.focus(); } else menuKeys(e); }}>
          {Object.keys(capabilities).map(id => <button type="button" role="menuitemradio" disabled={disabled} aria-checked={value.model === id} key={id} autoFocus={value.model === id}
            onClick={() => { onChange({ model: id, model_reasoning_effort: null, service_tier: 'auto' }); setModels(false); modelTrigger.current?.focus(); }}>{modelName(id)} {id === value.model ? '✓' : ''}</button>)}
        </div>}
      </div>
      <div className="effort-control"><div className="control-heading"><span>{t.reasoning}</span><strong>{effortLabel}</strong></div>
        <button type="button" className="default-effort" aria-pressed={effort == null} disabled={disabled || !allowed?.reasoning_efforts.includes(null)} onClick={() => onChange({ ...value, model_reasoning_effort: null })}>{t.modelDefault}</button>
        {efforts.length > 0 && <><input type="range" aria-label={t.reasoning} aria-valuetext={effortLabel} min={0} max={efforts.length - 1} step={1}
          value={Math.max(0, efforts.indexOf(effort || ''))} disabled={disabled} onChange={e => onChange({ ...value, model_reasoning_effort: efforts[Number(e.target.value)] })}
          onKeyDown={e => { const current = efforts.indexOf(effort || ''); let n: number | undefined;
            if (e.key === 'Home') n = 0; else if (e.key === 'End') n = efforts.length - 1;
            else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') n = Math.min(efforts.length - 1, current < 0 ? 0 : current + 1);
            else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') n = Math.max(0, current - 1);
            if (n !== undefined) { e.preventDefault(); onChange({ ...value, model_reasoning_effort: efforts[n] }); }
          }} /><div className="effort-stops">{efforts.map(e => <span key={e}>{e[0].toUpperCase() + e.slice(1)}</span>)}</div></>}
      </div>
      <fieldset className="speed-control"><legend>{t.speed}</legend><div className="segments">{(allowed?.service_tiers || ['auto']).map(tier => <button type="button" key={tier} aria-pressed={value.service_tier === tier} disabled={disabled} onClick={() => onChange({ ...value, service_tier: tier })}>{tier === 'fast' ? 'ϟ ' : ''}{speed(tier)}</button>)}</div></fieldset>
<fieldset><legend>{t.approvalMode}</legend><select aria-label={t.approvalMode} value="auto_review" disabled><option value="auto_review">{t.approvalAuto}</option></select><p>{t.approvalNote}</p></fieldset>
      <p>{t.optionsNote}</p>
    </div>}
  </div>;
}
