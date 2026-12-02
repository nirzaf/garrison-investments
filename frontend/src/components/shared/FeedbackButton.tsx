import { MessageSquare } from 'lucide-react';
import { Suspense, useRef, useState } from 'react';

import { lazyWithRetry } from './lazyWithRetry';

const FeedbackDialog = lazyWithRetry(() =>
  import('./FeedbackDialog').then(({ FeedbackDialog }) => ({
    default: FeedbackDialog
  }))
);

export function FeedbackButton({ screen }: { screen: string }) {
  const trigger = useRef<HTMLButtonElement>(null);
  const [state, setState] = useState<'unopened' | 'open' | 'closed'>('unopened');

  return (
    <>
      <button
        ref={trigger}
        type="button"
        aria-label="Send feedback"
        className="inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-md border border-theme-border px-2.5 text-sm text-theme-text-secondary hover:bg-theme-card-elevated focus-visible:outline-2 focus-visible:outline-brand-600"
        onClick={() => setState('open')}
      >
        <MessageSquare className="size-4" aria-hidden="true" />
        <span className="hidden sm:inline">Feedback</span>
      </button>

      {state !== 'unopened' ? (
        <Suspense fallback={<span role="status">Loading feedback…</span>}>
          <FeedbackDialog
            screen={screen}
            open={state === 'open'}
            onClose={() => {
              setState('closed');
              trigger.current?.focus();
            }}
          />
        </Suspense>
      ) : null}
    </>
  );
}
