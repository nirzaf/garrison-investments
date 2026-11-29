import type { ComponentProps, ReactNode } from 'react';

const variants = {
  primary: 'bg-brand-600 text-white hover:bg-brand-700',
  secondary: 'border border-theme-border-control hover:bg-theme-card-elevated',
  destructive: 'bg-[var(--error)] text-white',
  ghost: 'hover:bg-theme-card-elevated'
};

type Props = ComponentProps<'button'> & {
  variant?: keyof typeof variants;
  loading?: boolean;
  icon?: ReactNode;
};

export function Button({
  variant = 'secondary', loading, icon, children, className = '', type = 'button', disabled, ...props
}: Props) {
  return (
    <button {...props} type={type} disabled={disabled || loading} aria-busy={loading || undefined}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-60 md:min-h-10 ${variants[variant]} ${className}`}>
      {icon}
      {children}
      {loading && <span className="sr-only" role="status">Working…</span>}
    </button>
  );
}
