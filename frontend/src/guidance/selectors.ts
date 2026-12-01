import { sameScope } from '../api/offlineDb';
import {
  guideContent,
  guideHints,
  helpTopics,
  offlineSteps,
  type GuideHintView,
  type GuideId,
  type GuideStep,
  type HelpId
} from './registry';
import type { HelpContext } from './types';

function isEligible(context: HelpContext): boolean {
  return (
    context.authorized && context.current !== undefined && sameScope(context.owner, context.current)
  );
}

export function selectTooltip(id: HelpId, context: HelpContext) {
  return isEligible(context) ? helpTopics[id] : undefined;
}

export function selectGuide<View extends GuideId>(
  view: View,
  candidates: readonly (GuideStep<NoInfer<View>> | false | undefined)[],
  context: HelpContext
) {
  if (!isEligible(context)) return undefined;
  const content = guideContent[view];
  const text: Readonly<Record<string, string>> = content.steps;
  const availableOffline: readonly string[] = offlineSteps[view] ?? [];
  const eligible = [
    ...new Set(
      candidates.filter((step) => step && Object.prototype.hasOwnProperty.call(text, step))
    )
  ].filter((step) => Boolean(step));
  const steps = eligible.flatMap((step) =>
    step && (context.online || availableOffline.includes(step))
      ? [{ id: step, text: text[step] }]
      : []
  );
  return eligible.length
    ? {
        label: content.label,
        steps: steps.slice(0, 4),
        offline: !context.online && steps.length < eligible.length
      }
    : undefined;
}

export function selectDecisionHint(view: GuideHintView, context: HelpContext) {
  return isEligible(context) && context.online ? guideHints[view] : undefined;
}
