import { z } from 'zod';
import type { FormAdapter } from '../../api/formDrafts';
import { normalizeProjectCreate, type ProjectSetupDraft } from '../../api/projectSetup';

const retryPolicy = z.object({
  retryable: z.boolean(),
  retryAfter: z.number().optional(),
  retryAfterTooLong: z.boolean().optional()
});
export type ProjectFormSnapshot = {
  draft: ProjectSetupDraft;
  attemptKey: string | null;
  retryPolicy?: z.infer<typeof retryPolicy>;
};
const text = z.string();
const optionalText = text.nullish();
const milestone = z.object({
  rowId: text,
  name: text,
  discipline: optionalText,
  planned_start_date: optionalText,
  planned_end_date: optionalText,
  sort_order: z.union([z.number(), z.nan()])
});
const boq = z.object({
  rowId: text,
  milestoneId: text,
  item_code: text,
  description: text,
  discipline: optionalText,
  phase: optionalText,
  unit: text,
  planned_quantity: text,
  unit_rate: text
});

export function projectDraftAdapter(
  planningOnly: boolean,
  financial: boolean
): FormAdapter<ProjectFormSnapshot> {
  const fields = z.object({
    name: text,
    status: planningOnly ? z.literal('planning') : text,
    client_name: optionalText,
    contract_number: optionalText,
    location: optionalText,
    start_date: optionalText,
    target_end_date: text,
    description: optionalText,
    scope_of_work: text,
    milestones: z.array(milestone),
    boq_items: financial ? z.array(boq) : z.array(z.never()).max(0)
  });
  const schema = z.object({
    draft: financial
      ? fields.extend({ budget_amount: z.union([text, z.number()]).nullish() })
      : fields,
    attemptKey: z.uuid().nullable(),
    retryPolicy: retryPolicy.optional()
  });
  return {
    route: '/projects',
    formId: 'project-create',
    schemaVersion: 1,
    parse: (values) => {
      const snapshot = schema.parse(values);
      if (snapshot.attemptKey) normalizeProjectCreate(snapshot.draft);
      return snapshot;
    }
  };
}
