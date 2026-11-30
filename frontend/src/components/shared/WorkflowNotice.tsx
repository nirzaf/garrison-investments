import type { ReactNode } from 'react';

export function WorkflowNotice({
  stage,
  prerequisites,
  nextAction,
  blockedReason,
  resolution
}: {
  stage: string;
  prerequisites?: readonly string[];
  nextAction?: ReactNode;
  blockedReason?: string;
  resolution?: string;
}) {
  return (
    <div className="space-y-1 rounded-lg border border-theme-border bg-theme-card-elevated p-3 text-sm text-theme-text-secondary">
      <p className="font-semibold text-theme-text-primary">{stage}</p>
      {prerequisites && prerequisites.length > 0 && (
        <ul className="list-disc space-y-1 ps-5">
          {prerequisites.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
      {blockedReason && <p>{blockedReason}</p>}
      {resolution && <p>{resolution}</p>}
      {nextAction}
    </div>
  );
}
