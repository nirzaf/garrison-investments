import { sameScope } from '../api/offlineScope';
import { guideHints, type GuideHintView } from './registry';
import type { Guide, GuideStepCopy, GuideSteps, HelpContext, HelpEntry } from './types';

export const maxGuideSteps = 6;

function isEligible(context: HelpContext): boolean {
  return (
    context.authorized && context.current !== undefined && sameScope(context.owner, context.current)
  );
}

export function selectTooltip(entry: HelpEntry, context: HelpContext) {
  return isEligible(context) ? entry : undefined;
}

export function selectGuide<Step extends string>(
  guide: Guide<Step>,
  candidates: GuideSteps<Step>,
  context: HelpContext
) {
  if (!isEligible(context)) return undefined;
  const copy: Readonly<Record<string, GuideStepCopy>> = guide.steps;
  const eligible = [...new Set(candidates)].filter(
    (step): step is Step => typeof step === 'string' && step in copy
  );
  const steps = eligible.flatMap((id) => {
    if (!context.online && !guide.offline?.includes(id)) return [];
    const step = copy[id];
    return [{ id, ...(typeof step === 'string' ? { text: step } : step) }];
  });
  return eligible.length
    ? {
        label: guide.label,
        purpose: guide.purpose,
        steps: steps.slice(0, maxGuideSteps),
        offline: !context.online && steps.length < eligible.length
      }
    : undefined;
}

export function selectDecisionHint(view: GuideHintView, context: HelpContext) {
  return isEligible(context) && context.online ? guideHints[view] : undefined;
}
