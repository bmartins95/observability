import { createRequestId, REQUEST_ID_HEADER } from './requestId.js';

describe('createRequestId', () => {
  it('makes a fresh id the backend accepts', () => {
    const first = createRequestId();
    expect(first).toMatch(/^[A-Za-z0-9-]{8,64}$/);
    expect(createRequestId()).not.toBe(first);
  });

  it('names the header the backend reads', () => {
    expect(REQUEST_ID_HEADER).toBe('X-Request-Id');
  });
});
