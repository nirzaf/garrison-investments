import { Component, type ReactNode } from 'react';
import { Button } from './Button';

type ErrorBoundaryState = {
  hasError: boolean;
  chunk: boolean;
};

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, chunk: false };

  static getDerivedStateFromError(error: unknown): ErrorBoundaryState {
    return {
      hasError: true,
      chunk: error instanceof Error &&
        /dynamically imported module|loading chunk|module script|preload css/i.test(error.message)
    };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div role="alert" className="alert-error rounded-lg border border-theme-status-error-border px-4 py-6 text-sm">
          <p>{this.state.chunk && !navigator.onLine
            ? 'This screen is not available offline.'
            : 'This screen could not be loaded.'}</p>
          {this.state.chunk
            ? <Button className="mt-3" onClick={() => window.location.reload()}>Reload portal</Button>
            : <Button className="mt-3" onClick={() => this.setState({ hasError: false, chunk: false })}>Try again</Button>}
        </div>
      );
    }

    return this.props.children;
  }
}
