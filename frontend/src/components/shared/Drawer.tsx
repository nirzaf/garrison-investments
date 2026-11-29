import { Dialog } from './Dialog';
import type { ComponentProps } from 'react';

export function Drawer({ side = 'left', ...props }: Omit<ComponentProps<typeof Dialog>, 'placement'> & {
  side?: 'left' | 'right';
}) {
  return <Dialog closeOnBackdrop {...props} placement={side} />;
}
