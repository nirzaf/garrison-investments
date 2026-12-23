import type { ShiftListRecord } from '../../api/hr';

export function matchesShift(shift: ShiftListRecord, search: string) {
  const term = search.trim().toLowerCase();
  return [
    shift.employee_name,
    shift.employee_code,
    shift.shift_name,
    shift.project_name,
    shift.project_code,
    shift.project_id ? '' : 'no project'
  ].some((value) => value?.toLowerCase().includes(term));
}

/** Start from today when the shift is running, so recorded days are left alone. */
export function defaultChangeDate(
  shift: Pick<ShiftListRecord, 'effective_from' | 'effective_to'>,
  today: string
) {
  const running = today > shift.effective_from && (!shift.effective_to || today <= shift.effective_to);
  return running ? today : shift.effective_from;
}
