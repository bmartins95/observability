import { scrub } from './scrub.js';

export const MAX_MESSAGE = 500;
export const MAX_STACK = 4000;
const DEFAULT_MAX_REPORTS = 10;

export type ErrorKind = 'error' | 'unhandledrejection' | 'boundary';

export interface ErrorReport {
  app: string;
  release: string;
  kind: ErrorKind;
  message: string;
  stack?: string;
  route: string;
  userAgent: string;
  requestId?: string;
}

export interface ReportContext {
  kind?: ErrorKind;
  requestId?: string;
}

export interface ReporterOptions {
  endpoint: string;
  app: string;
  release: string;
  getHeaders?: () => Promise<Record<string, string>>;
  maxReports?: number;
}

export interface ErrorReporter {
  report: (error: unknown, context?: ReportContext) => void;
  uninstall: () => void;
}

function describe(error: unknown): { message: string; stack?: string } {
  if (error instanceof Error) return { message: `${error.name}: ${error.message}`, stack: error.stack };
  if (typeof error === 'string') return { message: error };
  try {
    return { message: JSON.stringify(error) ?? String(error) };
  } catch {
    return { message: String(error) };
  }
}

async function headersFor(getHeaders: ReporterOptions['getHeaders']): Promise<Record<string, string>> {
  if (!getHeaders) return {};
  try {
    return await getHeaders();
  } catch {
    // A signed-out visitor has no token; the report is still worth sending without one.
    return {};
  }
}

export function installErrorReporting(options: ReporterOptions): ErrorReporter {
  const maxReports = options.maxReports ?? DEFAULT_MAX_REPORTS;
  const seen = new Set<string>();

  async function send(report: ErrorReport): Promise<void> {
    const headers = await headersFor(options.getHeaders);
    try {
      await fetch(options.endpoint, {
        method: 'POST',
        keepalive: true,
        headers: { ...headers, 'Content-Type': 'application/json' },
        body: JSON.stringify(report),
      });
    } catch {
      // Reporting a failed report would loop; the error is already lost with the network.
    }
  }

  function report(error: unknown, context: ReportContext = {}): void {
    const { message, stack } = describe(error);
    const key = `${message}\n${stack?.split('\n')[1] ?? ''}`;
    if (seen.has(key) || seen.size >= maxReports) return;
    seen.add(key);
    void send({
      app: options.app,
      release: options.release,
      kind: context.kind ?? 'error',
      message: scrub(message, MAX_MESSAGE),
      ...(stack ? { stack: scrub(stack, MAX_STACK) } : {}),
      route: window.location.pathname,
      userAgent: navigator.userAgent.slice(0, 300),
      ...(context.requestId ? { requestId: context.requestId } : {}),
    });
  }

  const onError = (event: ErrorEvent): void => report(event.error ?? event.message, { kind: 'error' });
  const onRejection = (event: PromiseRejectionEvent): void => report(event.reason, { kind: 'unhandledrejection' });
  window.addEventListener('error', onError);
  window.addEventListener('unhandledrejection', onRejection);

  return {
    report,
    uninstall: () => {
      window.removeEventListener('error', onError);
      window.removeEventListener('unhandledrejection', onRejection);
    },
  };
}
