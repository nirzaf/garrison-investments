export function fields(form: HTMLFormElement) {
  return Object.fromEntries(
    Array.from(new FormData(form), ([k, v]) => [k, String(v).trim() || null])
  ) as Record<string, string | null>;
}
export function registration(form: HTMLFormElement) {
  const { project_id, calendar_id, shift_name, effective_from, effective_to, ...data } =
    fields(form);
  return {
    ...data,
    allocation: project_id
      ? { project_id, calendar_id, shift_name, effective_from, effective_to }
      : null
  };
}
