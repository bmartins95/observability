const URL_QUERY = /(https?:\/\/[^\s?#"']+)[?#][^\s"']*/g;
const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
const HEX = /\b0x[0-9a-fA-F]{40,}\b/g;
const BASE58 = /\b[1-9A-HJ-NP-Za-km-z]{32,44}\b/g;

export function scrub(text: string, limit: number): string {
  return text
    .replace(URL_QUERY, '$1')
    .replace(EMAIL, '[email]')
    .replace(HEX, '[hex]')
    .replace(BASE58, '[address]')
    .slice(0, limit);
}
