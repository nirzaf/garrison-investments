import { useEffect, useState } from 'react';
import type { NormalizedApiError } from '../../api/errors';
import { Button } from './Button';

type RecoveryAction = { label: string } & (
  { to: string } | { onClick: () => void; retry?: boolean }
);

export function ApiErrorNotice({
  error,
  actions = [],
  pending,
  fieldLabels,
  className = ''
}: {
  error: NormalizedApiError;
  actions?: RecoveryAction[];
  pending?: boolean;
  fieldLabels?: Readonly<Record<string, string>>;
  className?: string;
}) {
  const [elapsedDeadline, setElapsedDeadline] = useState<number>();
  const deadline = error.retryAfter;
  const waiting =
    error.retryAfterTooLong || (deadline !== undefined && deadline !== elapsedDeadline);
  useEffect(() => {
    if (deadline === undefined) return;
    const timer = window.setTimeout(
      () => setElapsedDeadline(deadline),
      Math.max(0, deadline - Date.now())
    );
    return () => window.clearTimeout(timer);
  }, [deadline]);

  if (error.cancelled) return null;
  const guidance = [...new Set([error.reason, error.resolution])].filter(
    (line) => line && line !== error.message
  );
  const issues = [
    ...new Set(
      error.fieldIssues.flatMap(({ field, message }) => {
        if (error.message.includes(message) || guidance.includes(message)) return [];
        const label =
          fieldLabels && Object.prototype.hasOwnProperty.call(fieldLabels, field)
            ? fieldLabels[field]
            : undefined;
        return [label ? `${label}: ${message}` : message];
      })
    )
  ];
  const permitted = actions.filter(
    (action) => !('retry' in action) || !action.retry || error.retryable
  );

  return (
    <div
      role="alert"
      tabIndex={-1}
      data-api-error-summary
      className={`alert-error rounded-lg p-3 text-sm ${className}`}
      aria-busy={pending || undefined}
    >
      <div className="space-y-1">
        <p className="font-semibold">{error.message}</p>
        {guidance.map((line) => (
          <p key={line}>{line}</p>
        ))}
        {error.supportReference ? <p>Support reference: {error.supportReference}.</p> : null}
        {issues.length > 0 && (
          <ul className="list-disc space-y-1 ps-5">
            {issues.map((issue) => (
              <li key={issue}>{issue}</li>
            ))}
          </ul>
        )}
      </div>
      {permitted.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-2">
          {permitted.map((action) =>
            'to' in action ? (
              <a key={action.label} className="button-secondary" href={action.to}>
                {action.label}
              </a>
            ) : (
              <Button
                key={action.label}
                onClick={action.onClick}
                disabled={pending || (action.retry && waiting)}
              >
                {action.label}
              </Button>
            )
          )}
        </div>
      )}
    </div>
  );
}
