import { installErrorReporting, MAX_MESSAGE, type ErrorReporter, type ReporterOptions } from './reporter.js';

const fetchMock = vi.fn<typeof fetch>();
let reporter: ErrorReporter | undefined;

function install(options: Partial<ReporterOptions> = {}): ErrorReporter {
  reporter = installErrorReporting({ endpoint: 'https://api.test/api/client-errors', app: 'datum', release: 'abc123', ...options });
  return reporter;
}

async function sentBodies(): Promise<Record<string, unknown>[]> {
  await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
  return fetchMock.mock.calls.map(([, init]) => JSON.parse(String(init?.body)) as Record<string, unknown>);
}

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetchMock);
  window.history.replaceState(null, '', '/wallet?address=0xabc#tab');
});

afterEach(() => {
  reporter?.uninstall();
  reporter = undefined;
  vi.unstubAllGlobals();
});

describe('installErrorReporting', () => {
  it('posts a scrubbed report with the route path only', async () => {
    const { report } = install();
    const error = new TypeError('failed for ana@example.com');
    report(error, { requestId: 'req-12345678' });
    const [body] = await sentBodies();
    expect(body).toMatchObject({
      app: 'datum',
      release: 'abc123',
      kind: 'error',
      message: 'TypeError: failed for [email]',
      route: '/wallet',
      requestId: 'req-12345678',
    });
    expect(typeof body.stack).toBe('string');
    expect(typeof body.userAgent).toBe('string');
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('https://api.test/api/client-errors');
    expect(init).toMatchObject({ method: 'POST', keepalive: true });
    expect(init?.headers).toMatchObject({ 'Content-Type': 'application/json' });
  });

  it('adds the headers the app provides', async () => {
    install({ getHeaders: async () => ({ Authorization: 'Bearer t' }) }).report(new Error('x'));
    await sentBodies();
    expect(fetchMock.mock.calls[0][1]?.headers).toMatchObject({ Authorization: 'Bearer t' });
  });

  it('still sends when the headers cannot be read', async () => {
    install({ getHeaders: async () => { throw new Error('signed out'); } }).report(new Error('x'));
    await sentBodies();
    expect(fetchMock.mock.calls[0][1]?.headers).toEqual({ 'Content-Type': 'application/json' });
  });

  it('sends each distinct error once', async () => {
    const { report } = install();
    const error = new Error('same');
    report(error);
    report(error);
    report(new Error('other'));
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  });

  it('stops after the per-page cap', async () => {
    const { report } = install({ maxReports: 2 });
    for (let i = 0; i < 5; i++) report(`error ${i}`);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  });

  it('describes strings, objects and values JSON cannot encode', async () => {
    const { report } = install();
    const circular: Record<string, unknown> = {};
    circular.self = circular;
    report('plain text');
    report({ code: 42 });
    report(undefined);
    report(circular);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(4));
    const messages = (await sentBodies()).map(b => b.message);
    expect(messages).toEqual(['plain text', '{"code":42}', 'undefined', '[object Object]']);
  });

  it('truncates long messages', async () => {
    install().report('x'.repeat(MAX_MESSAGE + 50));
    const [body] = await sentBodies();
    expect(String(body.message)).toHaveLength(MAX_MESSAGE);
  });

  it('reports uncaught errors and unhandled rejections', async () => {
    install();
    window.dispatchEvent(new ErrorEvent('error', { error: new Error('uncaught'), message: 'uncaught' }));
    window.dispatchEvent(new ErrorEvent('error', { message: 'Script error.' }));
    const rejection = new Event('unhandledrejection') as PromiseRejectionEvent;
    Object.defineProperty(rejection, 'reason', { value: new Error('rejected') });
    window.dispatchEvent(rejection);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
    const bodies = await sentBodies();
    expect(bodies.map(b => [b.kind, b.message])).toEqual([
      ['error', 'Error: uncaught'],
      ['error', 'Script error.'],
      ['unhandledrejection', 'Error: rejected'],
    ]);
  });

  it('stops listening after uninstall', async () => {
    install().uninstall();
    window.dispatchEvent(new ErrorEvent('error', { message: 'late' }));
    window.dispatchEvent(new Event('unhandledrejection'));
    await new Promise(resolve => setTimeout(resolve, 0));
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('swallows a failed send instead of reporting it', async () => {
    fetchMock.mockRejectedValue(new TypeError('offline'));
    const unhandled = vi.fn();
    window.addEventListener('unhandledrejection', unhandled);
    install().report(new Error('x'));
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await new Promise(resolve => setTimeout(resolve, 0));
    expect(unhandled).not.toHaveBeenCalled();
    window.removeEventListener('unhandledrejection', unhandled);
  });
});
