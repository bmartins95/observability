export const REQUEST_ID_HEADER = 'X-Request-Id';

export function createRequestId(): string {
  return crypto.randomUUID();
}
