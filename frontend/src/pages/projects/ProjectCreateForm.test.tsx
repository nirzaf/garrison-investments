import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { ProjectCreateForm } from './ProjectCreateForm';

describe('project creation financial boundary', () => {
  it('hides commercial inputs and locks initial status for MEP', () => {
    const html = renderToStaticMarkup(
      <ProjectCreateForm planningOnly allowFinancialSetup={false} onCreated={() => {}} onCancel={() => {}} />
    );
    expect(html).not.toContain('Budget');
    expect(html).not.toContain('Add BOQ item');
    expect(html).not.toContain('BOQ description');
    expect(html).toContain('disabled');
  });
  it('allows GPM to choose any initial status while keeping financial fields out of the form', () => {
    const html = renderToStaticMarkup(
      <ProjectCreateForm planningOnly={false} allowFinancialSetup={false} onCreated={() => {}} onCancel={() => {}} />
    );
    expect(html).toMatch(/<select(?![^>]*disabled)[^>]*><option value="planning"/);
    expect(html).toContain('<option value="active">Active</option>');
    expect(html).toContain('<option value="on_hold">On hold</option>');
    expect(html).not.toContain('Budget');
    expect(html).not.toContain('Add BOQ item');
  });
  it('starts directors with an optional BOQ and mandatory project fields', () => {
    const html = renderToStaticMarkup(
      <ProjectCreateForm planningOnly={false} allowFinancialSetup onCreated={() => {}} onCancel={() => {}} />
    );
    expect(html).toContain('Budget');
    expect(html).toContain('Project name');
    expect(html).toContain('Scope of work');
    expect(html).toContain('Target end date');
    expect(html).toContain('BOQ items can be added after project creation.');
    expect(html).toContain('Add BOQ item');
    expect(html).not.toContain('BOQ description');
  });
});
