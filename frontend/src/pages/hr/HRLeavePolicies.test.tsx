import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';

import type { HrSchemas } from '../../api/hr';
import { HRLeavePolicies } from './HRLeavePolicies';

const makerId = '11111111-1111-1111-1111-111111111111';
const reviewerId = '22222222-2222-2222-2222-222222222222';
type AnnualRules = Extract<
  NonNullable<HrSchemas['LeavePolicyResponse']['entitlement_rules']>,
  { profile: 'garrisons_annual_v1' }
>;
const rules: AnnualRules = {
  profile: 'garrisons_annual_v1',
  source_reference: 'SYNTHETIC-CFG01/rev-1; not HR policy evidence',
  calendar_year_basis: 'calendar_join_year',
  service_start_rule: 'current_continuous_employment_only',
  rehire_rule: 'current_period_only',
  completed_month_rule: 'clamp_from_original_start',
  seven_day_block_basis: 'calendar_days',
  second_year_brackets: [
    { from_month: 3, from_day: 1, through_month: 2, through_day: 28, days: '4.01' },
    { from_month: 2, from_day: 29, through_month: 2, through_day: 29, days: '13.99' }
  ]
};

const policy: HrSchemas['LeavePolicyResponse'] = {
  id: '33333333-3333-3333-3333-333333333333',
  code: 'SYNTHETIC-CFG01', name: 'Synthetic annual proposal',
  leave_type_id: '44444444-4444-4444-4444-444444444444',
  employment_category: null, annual_entitlement_days: '14.00', accrual_frequency: 'annual',
  prorate_by_calendar_day: false, count_last_working_day: true, max_carry_forward_days: '0.00',
  allow_negative_balance: false, expire_excess_on_rollover: true,
  status: 'draft', effective_from: '2026-01-01', effective_to: '2026-12-31',
  created_by_id: makerId, rejection_reason: null, is_active: false,
  approved_by_id: null, approved_at: null, created_at: '2026-01-01T00:00:00Z',
  entitlement_rules: rules
};

function renderPolicy(userId = reviewerId, proposed = policy): string {
  const client = new QueryClient();
  client.setQueryData(['hr', 'leave-policies', userId], { items: [proposed], total: 1 });
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <HRLeavePolicies userId={userId} leaveTypes={[]} />
    </QueryClientProvider>
  ).replace(/<!-- -->/g, '');
}

describe('CFG-01 proposal review', () => {
  it('shows the exact source, effective window and all proposed bracket boundaries before review', () => {
    const html = renderPolicy();
    expect(html).toContain(rules.source_reference);
    expect(html).toContain('2026-01-01 through 2026-12-31');
    expect(html).toContain('Second-year annual entitlement brackets');
    expect(html).toContain('03-01');
    expect(html).toContain('02-28');
    expect(html).toContain('02-29');
    expect(html).toContain('4.01');
    expect(html).toContain('13.99');
    expect(html.indexOf('13.99')).toBeLessThan(html.indexOf('Approve leave policy'));
  });

  it('shows the maker the proposal without offering their own approval', () => {
    const html = renderPolicy(makerId);
    expect(html).toContain(rules.source_reference);
    expect(html).not.toContain('Approve leave policy');
    expect(html).not.toContain('Reject leave policy');
  });

  it('retains the generic policy view without a fabricated source or bracket table', () => {
    const html = renderPolicy(reviewerId, { ...policy, entitlement_rules: null });
    expect(html).not.toContain('Second-year annual entitlement brackets');
    expect(html).not.toContain(rules.source_reference);
    expect(html).toContain('Approve leave policy');
  });
});
