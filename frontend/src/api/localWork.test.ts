import { describe, expect, it } from 'vitest';

import { summarizeLocalWork } from './localWork';

describe('summarizeLocalWork', () => {
  it('describes each draft in plain words and lists ones that need a look first', () => {
    const items = summarizeLocalWork(
      [
        { localDraftId: 'r-1', savedAt: '2026-12-11T08:00:00Z', syncState: 'retry' },
        { localDraftId: 'r-2', savedAt: '2026-12-10T08:00:00Z', syncState: 'conflict' }
      ],
      [{ localDraftId: 'supervisor-update' }],
      [
        { localDraftId: 'f-1', formId: 'project-create', route: '/projects', state: 'editing',
          updatedAt: '2026-12-11T09:00:00Z' },
        { localDraftId: 'f-2', formId: 'project-create', route: '/projects', state: 'cleared' }
      ]
    );
    expect(items.map((item) => [item.title, item.detail, item.to])).toEqual([
      ['Daily report draft', 'Changed elsewhere. Open it to choose a version', '/reports/daily?draft=r-2'],
      ['New project setup', 'Saved on this device and not yet submitted', '/projects?create=1'],
      ['Daily report draft', 'Waiting to sync when the connection returns', '/reports/daily?draft=r-1'],
      ['Site update draft', 'Saved on this device and not yet submitted', '/reports/supervisor-update']
    ]);
  });

  it('flags site update photos still waiting to upload', () => {
    const [item] = summarizeLocalWork([], [{ localDraftId: 'supervisor-update-evidence' }], []);
    expect(item).toMatchObject({ detail: 'Has photos waiting to upload', attention: true });
  });

  it('falls back to the form route for forms it does not know', () => {
    const [item] = summarizeLocalWork([], [], [
      { localDraftId: 'f-3', formId: 'someday-form', route: '/hr', state: 'failed' }
    ]);
    expect(item).toMatchObject({
      title: 'Unsaved form', to: '/hr', detail: 'The last save failed. Your inputs are kept', attention: true
    });
  });
});
