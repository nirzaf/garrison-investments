import { useId, useRef, useState, type KeyboardEvent } from 'react';

import { guideLabels, type GuideHintView } from '../../guidance/registry';
import { selectGuide } from '../../guidance/selectors';
import type { Guide, GuideSteps, HelpIdentity } from '../../guidance/types';
import { Button } from '../shared/Button';
import { useGuidance } from './guidanceContext';
import { useGuidePreference } from './useGuidePreference';
import './help.css';

export function PageGuide<Step extends string>({
  guide,
  steps,
  stage,
  hint,
  authorized = true,
  reserve = false,
  freshAt = 0
}: {
  guide: Guide<Step>;
  steps: GuideSteps<Step>;
  stage?: string;
  hint?: GuideHintView;
  authorized?: boolean;
  reserve?: boolean;
  freshAt?: number;
}) {
  const { portal, eligibility } = useGuidance(authorized);
  const selected = selectGuide(guide, steps, {
    ...eligibility,
    online: eligibility.online && freshAt >= (portal?.resumedAt ?? 0)
  });
  if (!selected || !portal?.owner) {
    return reserve ? (
      <span className="inline-block h-11 w-[4.75rem] shrink-0" aria-hidden="true" />
    ) : null;
  }
  return (
    <GuideDisclosure
      key={JSON.stringify([portal.viewKey, guide.label, stage])}
      {...selected}
      keepOpen={guide.keepOpen}
      stage={stage}
      hint={hint}
      owner={portal.owner}
      connected={portal.online}
    />
  );
}

function GuideDisclosure({
  label,
  purpose,
  steps,
  stage,
  hint,
  owner,
  offline,
  keepOpen = false,
  connected
}: {
  label: string;
  purpose: string;
  steps: NonNullable<ReturnType<typeof selectGuide>>['steps'];
  stage?: string;
  hint?: GuideHintView;
  owner: HelpIdentity;
  offline: boolean;
  keepOpen?: boolean;
  connected: boolean;
}) {
  const id = useId();
  const titleId = `${id}-heading`;
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  // Steps can arrive while a page loads, so new ones keep an open guide open. Losing one can
  // mean lost access or a changed record, so the reader has to ask again.
  const ids = steps.map((step) => step.id).join();
  const [shown, setShown] = useState(ids);
  if (shown !== ids) {
    setShown(ids);
    const current = new Set(ids.split(','));
    if (open && !keepOpen && shown && shown.split(',').some((id) => !current.has(id))) setOpen(false);
  }
  const preference = useGuidePreference(open ? owner : undefined, hint);
  const close = () => {
    setOpen(false);
    trigger.current?.focus({ preventScroll: true });
  };
  function cancel(event: KeyboardEvent) {
    if (!open || event.key !== 'Escape') return;
    event.preventDefault();
    event.stopPropagation();
    close();
  }

  return (
    <div className="min-w-0 max-w-full" onKeyDown={cancel}>
      <Button
        ref={trigger}
        variant="ghost"
        className="w-[4.75rem] !px-2 text-theme-text-secondary"
        aria-label={`${guideLabels.open}: ${label}`}
        aria-controls={id}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {guideLabels.open}
      </Button>
      <section id={id} aria-labelledby={titleId} hidden={!open} className="help-disclosure w-[min(20rem,calc(100vw-4rem))]">
        {open && (
          <>
            <h3 id={titleId} className="font-semibold">
              {guideLabels.heading}
            </h3>
            <p className="mt-1">{purpose}</p>
            {stage && <p className="mt-1 capitalize text-theme-text-secondary">{stage}</p>}
            {steps.length > 0 && (
              <ul className="mt-2 list-disc space-y-2 ps-5">
                {steps.map((step) => (
                  <li key={step.id}>
                    {step.text}
                    {(['needs', 'result', 'avoid'] as const).map(
                      (detail) =>
                        step[detail] && (
                          <span key={detail} className="block text-theme-text-secondary">
                            {guideLabels[detail]} {step[detail]}
                          </span>
                        )
                    )}
                  </li>
                ))}
              </ul>
            )}
            {offline && (
              <p className="mt-2">{connected ? guideLabels.refresh : guideLabels.offline}</p>
            )}
            {(preference.state === 'temporary' || preference.state === 'unavailable') && (
              <p className="mt-2 text-theme-text-secondary">{guideLabels.storage}</p>
            )}
            <Button variant="ghost" className="mt-1 !px-2" onClick={close}>
              {guideLabels.close}
            </Button>
          </>
        )}
      </section>
    </div>
  );
}
