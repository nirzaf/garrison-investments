import { useId, useRef, useState, type KeyboardEvent } from 'react';

import {
  guideLabels,
  type GuideHintView,
  type GuideId,
  type GuideStep
} from '../../guidance/registry';
import { selectGuide } from '../../guidance/selectors';
import type { HelpIdentity } from '../../guidance/types';
import { Button } from '../shared/Button';
import { useGuidance } from './guidanceContext';
import { useGuidePreference } from './useGuidePreference';

export function PageGuide<View extends GuideId>({
  view,
  steps,
  stage,
  hint,
  authorized = true,
  reserve = false,
  freshAt = 0
}: {
  view: View;
  steps: readonly (GuideStep<NoInfer<View>> | false | undefined)[];
  stage?: string;
  hint?: GuideHintView;
  authorized?: boolean;
  reserve?: boolean;
  freshAt?: number;
}) {
  const { portal, eligibility } = useGuidance(authorized);
  const selected = selectGuide(view, steps, {
    ...eligibility,
    online: eligibility.online && freshAt >= (portal?.resumedAt ?? 0)
  });
  if (!selected || !portal?.owner) {
    return reserve ? (
      <span className="inline-block h-11 w-[4.75rem] shrink-0" aria-hidden="true" />
    ) : null;
  }
  // Register rows can arrive after opening the guide. Keep it open as the list loads,
  // but retain step-based resets for sensitive workflows such as payroll access loss.
  const resetSteps =
    view === 'finance' || view === 'quotations' ? [] : selected.steps.map((step) => step.id);
  return (
    <GuideDisclosure
      key={JSON.stringify([portal.viewKey, view, stage, ...resetSteps])}
      {...selected}
      stage={stage}
      hint={hint}
      owner={portal.owner}
      connected={portal.online}
    />
  );
}

function GuideDisclosure({
  label,
  steps,
  stage,
  hint,
  owner,
  offline,
  connected
}: {
  label: string;
  steps: readonly { id: string; text: string }[];
  stage?: string;
  hint?: GuideHintView;
  owner: HelpIdentity;
  offline: boolean;
  connected: boolean;
}) {
  const id = useId();
  const titleId = `${id}-heading`;
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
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
      <section id={id} aria-labelledby={titleId} hidden={!open} className="help-disclosure w-80">
        {open && (
          <>
            <h3 id={titleId} className="font-semibold">
              {guideLabels.heading}
            </h3>
            {stage && <p className="mt-1 capitalize text-theme-text-secondary">{stage}</p>}
            {steps.length > 0 && (
              <ul className="mt-2 list-disc space-y-1 ps-5">
                {steps.map((step) => (
                  <li key={step.id}>{step.text}</li>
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
