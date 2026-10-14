import { scrub } from './scrub.js';

describe('scrub', () => {
  it('drops query strings and fragments from URLs', () => {
    expect(scrub('GET https://api.example.com/v1/prices?ids=btc,eth#top failed', 500)).toBe(
      'GET https://api.example.com/v1/prices failed',
    );
  });

  it('masks e-mails, hex addresses and base58 addresses', () => {
    const text =
      'user ana@example.com wallet 0x52908400098527886E0F7030069857D2E4169EE7 ' +
      'sol 7EcDhSYGxXyscszYEp35KHN8vvw3svAuLKTzXwCFLtV';
    expect(scrub(text, 500)).toBe('user [email] wallet [hex] sol [address]');
  });

  it('masks transaction hashes', () => {
    expect(scrub(`tx 0x${'ab'.repeat(32)} reverted`, 500)).toBe('tx [hex] reverted');
  });

  it('keeps ordinary text and truncates it', () => {
    expect(scrub('TypeError: cannot read properties of undefined', 9)).toBe('TypeError');
  });
});
