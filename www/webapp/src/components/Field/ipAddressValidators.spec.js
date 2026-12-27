import { describe, expect, it } from 'vitest';

import { enclosingNetwork, ip4Address, ip6Address, ipAddressOrSubnet, noHostBits } from './ipAddressValidators';

function validate(validator, value) {
  return validator.$validator(value);
}

describe('ipAddressValidators', () => {
  it('validates IPv4 addresses', () => {
    expect(validate(ip4Address, '203.0.113.11')).toBe(true);
    expect(validate(ip4Address, '0.0.0.0')).toBe(true);
    expect(validate(ip4Address, '255.255.255.255')).toBe(true);

    expect(validate(ip4Address, '2001:db8::1')).toBe(false);
    expect(validate(ip4Address, '256.0.0.1')).toBe(false);
    expect(validate(ip4Address, '192.0.2')).toBe(false);
    expect(validate(ip4Address, '192.0.2.01')).toBe(false);
  });

  it('validates IPv6 addresses', () => {
    expect(validate(ip6Address, '2001:db8::1')).toBe(true);
    expect(validate(ip6Address, '::1')).toBe(true);
    expect(validate(ip6Address, '::')).toBe(true);
    expect(validate(ip6Address, '2001:db8:0:0:0:0:2:1')).toBe(true);
    expect(validate(ip6Address, '::ffff:192.0.2.128')).toBe(true);
    expect(validate(ip6Address, '2001:db8::192.0.2.128')).toBe(true);

    expect(validate(ip6Address, '203.0.113.11')).toBe(false);
    expect(validate(ip6Address, '2001:db8:::1')).toBe(false);
    expect(validate(ip6Address, '2001:db8::1::2')).toBe(false);
    expect(validate(ip6Address, '2001:db8::g')).toBe(false);
    expect(validate(ip6Address, 'fe80::1%eth0')).toBe(false);
  });

  it('validates IP addresses with optional subnet prefixes', () => {
    expect(validate(ipAddressOrSubnet, '192.0.2.0')).toBe(true);
    expect(validate(ipAddressOrSubnet, '192.0.2.0/24')).toBe(true);
    expect(validate(ipAddressOrSubnet, '2001:db8::')).toBe(true);
    expect(validate(ipAddressOrSubnet, '2001:db8::/32')).toBe(true);
    expect(validate(ipAddressOrSubnet, '::ffff:192.0.2.128/128')).toBe(true);

    expect(validate(ipAddressOrSubnet, '192.0.2.0/33')).toBe(false);
    expect(validate(ipAddressOrSubnet, '2001:db8::/129')).toBe(false);
    expect(validate(ipAddressOrSubnet, '2001:db8::/-1')).toBe(false);
    expect(validate(ipAddressOrSubnet, '2001:db8::/32/32')).toBe(false);
  });

  it('finds the network of an address with host bits set', () => {
    expect(enclosingNetwork('10.1.2.3/24')).toBe('10.1.2.0/24');
    expect(enclosingNetwork('192.0.2.129/25')).toBe('192.0.2.128/25');
    expect(enclosingNetwork('255.255.255.255/0')).toBe('0.0.0.0/0');
    expect(enclosingNetwork('2001:db8::ee/64')).toBe('2001:db8::/64');
    expect(enclosingNetwork('2001:DB8:0:0:1:0:0:1/112')).toBe('2001:db8:0:0:1::/112');
    expect(enclosingNetwork('2001:db8:10:0:1:2:3:4/127')).toBe(null);
    expect(enclosingNetwork('2001:db8:10:0:1:2:3:5/127')).toBe('2001:db8:10:0:1:2:3:4/127');
    expect(enclosingNetwork('1:0:0:2:0:0:0:3/127')).toBe('1:0:0:2::2/127');
    expect(enclosingNetwork('::1/0')).toBe('::/0');
    expect(enclosingNetwork('::ffff:192.0.2.129/120')).toBe('::ffff:c000:200/120');
  });

  it('accepts networks and single addresses as free of host bits', () => {
    for (const value of ['', '10.1.2.3', '10.1.2.3/32', '10.1.2.0/24', '0.0.0.0/0',
      '2001:db8::ee', '2001:db8::ee/128', '2001:db8::/64', '::/0']) {
      expect(validate(noHostBits, value), value).toBe(true);
    }
    expect(validate(noHostBits, '10.1.2.3/24')).toBe(false);
    expect(validate(noHostBits, '2001:db8::ee/64')).toBe(false);
    // Left to ipAddressOrSubnet
    expect(validate(noHostBits, 'nonsense/64')).toBe(true);
  });
});
