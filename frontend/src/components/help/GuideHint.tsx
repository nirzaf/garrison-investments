import { X } from 'lucide-react';
import { guideLabels, type GuideHintView } from '../../guidance/registry';
import { selectDecisionHint } from '../../guidance/selectors';
import type { HelpTarget } from '../../guidance/types';
import { Button } from '../shared/Button';
import { useGuidance } from './guidanceContext';
import { useGuidePreference } from './useGuidePreference';

export function GuideHint({
  view,
  eligible,
  focusTarget
}: {
  view: GuideHintView;
  eligible: boolean;
  focusTarget: (target: HelpTarget) => void;
}) {
  const { portal, eligibility } = useGuidance(eligible);
  const hint = selectDecisionHint(view, eligibility);
  const preference = useGuidePreference(hint ? portal?.owner : undefined, view);
  const hidden = preference.state === 'dismissed' || preference.state === 'temporary';
  return (
    <div className="help-hint-slot">
      {hint && (
        <div
          className={`help-inline-hint ${hidden ? 'invisible' : ''}`}
          aria-hidden={hidden || undefined}
        >
          <p>{hint.text}</p>
          <div className="flex items-center gap-1">
            <Button variant="ghost" className="!px-2" onClick={() => focusTarget(hint.target)}>
              {hint.action}
            </Button>
            <Button
              variant="ghost"
              className="min-w-11 !px-2"
              aria-label={guideLabels.dismiss}
              onClick={() => {
                preference.dismiss();
                focusTarget(hint.target);
              }}
            >
              <X size={16} aria-hidden="true" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
