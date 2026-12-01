import { describe, expect, it } from 'vitest';
import {
  guideContent,
  guideHints,
  helpSources,
  helpTopics,
  offlineSteps,
  type HelpId
} from './registry';
import { selectDecisionHint, selectGuide, selectTooltip } from './selectors';
import type { HelpContext } from './types';

const owner = { ownerUserId: 'owner-a', namespace: 'synthetic', generation: 'one' };
const authorized: HelpContext = { authorized: true, owner, current: owner, online: true };

describe('guidance eligibility and copy', () => {
  it('has short copy, valid revisions, and only registered offline steps', () => {
    for (const [id, entry] of Object.entries(helpTopics)) {
      expect(entry.revision).toBeGreaterThan(0);
      expect(helpSources[id as HelpId].length).toBeGreaterThan(0);
      expect(entry.text.split(/\s+/).length).toBeLessThanOrEqual(45);
    }
    for (const entry of Object.values(guideContent)) {
      for (const step of Object.values(entry.steps))
        expect(step.split(/\s+/).length).toBeLessThanOrEqual(30);
    }
    for (const [view, steps] of Object.entries(offlineSteps)) {
      expect(
        steps.every((step) => step in guideContent[view as keyof typeof guideContent].steps)
      ).toBe(true);
    }
    expect(new Set(Object.values(guideHints).map((hint) => hint.id)).size).toBe(
      Object.keys(guideHints).length
    );
  });

  it.each([
    { ...authorized, authorized: false },
    { ...authorized, current: undefined },
    { ...authorized, current: { ...owner, ownerUserId: 'owner-b' } },
    { ...authorized, current: { ...owner, namespace: 'another-api' } },
    { ...authorized, current: { ...owner, generation: 'two' } }
  ])('filters the entire guide when the surface or active identity is unavailable', (denied) => {
    expect(selectGuide('projectDetails', ['edit'], denied)).toBeUndefined();
    expect(selectTooltip('boq', denied)).toBeUndefined();
    expect(selectDecisionHint('dailyReports', denied)).toBeUndefined();
  });

  it('includes only the supplied actions, deduplicates, and bounds the list', () => {
    expect(
      selectGuide('projectDetails', ['overview', false, undefined, 'overview'], authorized)?.steps
    ).toEqual([{ id: 'overview', text: guideContent.projectDetails.steps.overview }]);
    expect(selectGuide('approvals', [false, undefined], authorized)).toBeUndefined();
    expect(
      selectGuide('approvals', ['workflow', 'approve', 'reject', 'return', 'delegate'], authorized)
        ?.steps
    ).toHaveLength(4);
  });

  it('allows only local draft instructions and authorized read help during disconnection', () => {
    const offline = { ...authorized, online: false };
    expect(selectGuide('dailyReports', ['draft', 'submit'], offline)).toMatchObject({
      offline: true,
      steps: [{ id: 'draft' }]
    });
    expect(selectGuide('hrLeave', ['reroute'], offline)).toMatchObject({
      offline: true,
      steps: []
    });
    expect(selectTooltip('reportDraft', offline)).toBeDefined();
    expect(selectDecisionHint('dailyReports', offline)).toBeUndefined();
  });
});
