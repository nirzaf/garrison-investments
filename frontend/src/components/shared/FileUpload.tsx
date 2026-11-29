import type { ComponentProps } from 'react';
import { Button } from './Button';
import { FileDropZone } from './FileDropZone';

export function FileUpload({ selectedFiles, error, transfer, onCancel, onRetry, ...picker }: ComponentProps<typeof FileDropZone> & {
  selectedFiles?: readonly Pick<File, 'name' | 'size'>[];
  error?: string;
  transfer?: { status: 'uploading' | 'finishing'; percentage?: number };
  onCancel?: () => void;
  onRetry?: () => void;
}) {
  return <div className="space-y-2">
    <FileDropZone {...picker} />
    {!!selectedFiles?.length && <ul aria-label="Selected files" className="text-sm text-theme-text-secondary">
      {selectedFiles.map((file, index) => <li key={index} className="break-all">
        {file.name} · {(file.size / 1024).toLocaleString(undefined, { maximumFractionDigits: 1 })} KiB
      </li>)}
    </ul>}
    {transfer && <div role="status" className="text-sm">
      <span>{transfer.status === 'finishing' ? 'Finishing…' : 'Uploading…'}</span>
      <progress className="block w-full" max={100} value={transfer.percentage} aria-label={picker.label} />
    </div>}
    {error && <p role="alert" className="alert-error rounded-lg p-2 text-sm">{error}</p>}
    {(onCancel || onRetry) && <div className="flex flex-wrap gap-2">
      {onCancel && <Button onClick={onCancel}>Cancel upload</Button>}
      {onRetry && <Button onClick={onRetry}>Retry upload</Button>}
    </div>}
  </div>;
}
