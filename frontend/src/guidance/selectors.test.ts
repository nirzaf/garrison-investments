import { describe, expect, it } from 'vitest';

import { projectGuides, projectHelp } from './content/projects';
import { recordGuides } from './content/records';
import { guideContent, guideHints, helpTopics, registrySources } from './registry';
import { maxGuideSteps, selectDecisionHint, selectGuide, selectTooltip } from './selectors';
import type { Guide, GuideStepCopy, HelpContext, HelpEntry } from './types';

const owner = { ownerUserId: 'owner-a', namespace: 'synthetic', generation: 'one' };
const authorized: HelpContext = { authorized: true, owner, current: owner, online: true };
const words = (text: string) => text.trim().split(/\s+/).length;

type Module = {
  file: string;
  guides: Record<string, Guide>;
  help: Record<string, HelpEntry>;
  sources: Record<string, string>;
};
const modules: Module[] = [
  {
    file: 'registry',
    guides: guideContent as Record<string, Guide>,
    help: helpTopics,
    sources: registrySources
  },
  ...Object.entries(
    import.meta.glob<Record<string, Record<string, unknown>>>('./content/*.ts', { eager: true })
  ).map(([file, exported]) => {
    const pick = (suffix: string) =>
      Object.entries(exported).find(([name]) => name.endsWith(suffix))?.[1] ?? {};
    return {
      file,
      guides: pick('Guides') as Module['guides'],
      help: pick('Help') as Module['help'],
      sources: pick('Sources') as Module['sources']
    };
  })
];
const allGuides = modules.flatMap(({ file, guides }) =>
  Object.entries(guides).map(([id, guide]) => ({ name: `${file} ${id}`, guide }))
);
const lines = (step: GuideStepCopy) => (typeof step === 'string' ? [step] : Object.values(step));

describe('guidance copy', () => {
  it('finds every content module', () => {
    expect(modules.length).toBeGreaterThanOrEqual(10);
    expect(allGuides.length).toBeGreaterThanOrEqual(60);
  });

  it.each(modules)('names the controlling evidence for each entry in $file', (module) => {
    expect(Object.keys(module.sources).sort()).toEqual(
      [...Object.keys(module.guides), ...Object.keys(module.help)].sort()
    );
    for (const source of Object.values(module.sources)) expect(source).toBeTruthy();
    for (const entry of Object.values(module.help)) {
      expect(entry.label).toBeTruthy();
      expect(words(entry.text)).toBeLessThanOrEqual(45);
    }
  });

  it.each(allGuides)('keeps $name short and its offline steps real', ({ guide }) => {
    expect(words(guide.purpose)).toBeLessThanOrEqual(25);
    for (const step of Object.values(guide.steps))
      for (const line of lines(step)) expect(words(line), line).toBeLessThanOrEqual(30);
    for (const step of guide.offline ?? []) expect(guide.steps).toHaveProperty(step);
  });

  it('gives each guide its own label, so two on one page can be told apart', () => {
    const labels = allGuides.map(({ guide }) => guide.label);
    expect(labels.filter((label, index) => labels.indexOf(label) !== index)).toEqual([]);
  });

  it('gives each hint its own identity', () => {
    const ids = Object.values(guideHints).map((hint) => hint.id);
    expect(new Set(ids).size).toBe(ids.length);
  });
});

describe('guidance eligibility', () => {
  it.each([
    { ...authorized, authorized: false },
    { ...authorized, current: undefined },
    { ...authorized, current: { ...owner, ownerUserId: 'owner-b' } },
    { ...authorized, current: { ...owner, namespace: 'another-api' } },
    { ...authorized, current: { ...owner, generation: 'two' } }
  ])('hides everything when the surface or active identity is unavailable', (denied) => {
    expect(selectGuide(projectGuides.projectDetails, ['edit'], denied)).toBeUndefined();
    expect(selectTooltip(projectHelp.boq, denied)).toBeUndefined();
    expect(selectDecisionHint('dailyReports', denied)).toBeUndefined();
  });

  it('includes only the supplied actions, once each', () => {
    expect(
      selectGuide(
        projectGuides.projectDetails,
        ['overview', false, undefined, null, '', 'overview'],
        authorized
      )?.steps
    ).toEqual([{ id: 'overview', text: projectGuides.projectDetails.steps.overview }]);
    expect(selectGuide(recordGuides.approvals, [false, undefined], authorized)).toBeUndefined();
  });

  it('bounds the list and keeps the caller’s order', () => {
    const steps = selectGuide(
      recordGuides.approvals,
      ['clear', 'delegate', 'return', 'reject', 'approve', 'workflow', 'reports', 'outbox'],
      authorized
    )?.steps;
    expect(steps).toHaveLength(maxGuideSteps);
    expect(steps?.[0]?.id).toBe('clear');
  });

  it('passes on what a step needs, its result and what to avoid', () => {
    const [step] =
      selectGuide(projectGuides.projects, ['create'], authorized)?.steps ?? [];
    expect(step).toMatchObject({
      id: 'create',
      needs: expect.any(String),
      result: expect.any(String),
      avoid: expect.any(String)
    });
  });

  it('allows only local draft instructions and authorized read help while offline', () => {
    const offline = { ...authorized, online: false };
    expect(selectGuide(guideContent.dailyReports, ['draft', 'submit'], offline)).toMatchObject({
      offline: true,
      steps: [{ id: 'draft' }]
    });
    expect(selectGuide(recordGuides.approvals, ['approve'], offline)).toMatchObject({
      offline: true,
      steps: []
    });
    expect(selectTooltip(helpTopics.reportDraft, offline)).toBeDefined();
    expect(selectDecisionHint('dailyReports', offline)).toBeUndefined();
  });
});
