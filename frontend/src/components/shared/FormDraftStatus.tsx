export function FormDraftStatus({
  message,
  savedAt,
  warning
}: {
  message: string;
  savedAt?: string;
  warning?: boolean;
}) {
  return (
    <div className="my-2 text-sm text-theme-text-secondary" role={warning ? 'alert' : 'status'}>
      {message}
      {savedAt && (
        <>
          {' '}
          · Last local save:{' '}
          <time dateTime={savedAt}>{new Date(savedAt).toLocaleTimeString()}</time>
        </>
      )}
    </div>
  );
}
