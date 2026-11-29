type Event = { id: string; stage: string; time: string; actor?: string | null; comment?: string | null };

export function WorkflowTimeline({ events }: { events: Event[] }) {
  return (
    <ol className="mt-2 divide-y divide-theme-border border-s border-theme-border ps-4">
      {events.map(({ id, stage, time, actor, comment }) => (
        <li key={id} className="break-words py-2 text-sm">
          <p className="font-medium">{stage}</p>
          <time className="text-theme-text-secondary" dateTime={time}>{new Date(time).toLocaleString()}</time>
          {actor && <p className="text-theme-text-secondary">{actor}</p>}
          {comment && <p className="mt-1 whitespace-pre-wrap">{comment}</p>}
        </li>
      ))}
    </ol>
  );
}
