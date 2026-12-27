import { helpers } from '@vuelidate/validators';

function isIPv4Address(value) {
  if (!helpers.req(value)) {
    return true;
  }
  if (typeof value !== 'string') {
    return false;
  }

  const parts = value.split('.');
  return parts.length === 4 && parts.every((part) => {
    if (!/^\d+$/.test(part) || (part.length > 1 && part.startsWith('0'))) {
      return false;
    }
    const number = Number(part);
    return number >= 0 && number <= 255;
  });
}

function isIPv6HexGroup(value) {
  return /^[0-9a-fA-F]{1,4}$/.test(value);
}

function isIPv6Address(value) {
  if (!helpers.req(value)) {
    return true;
  }
  if (typeof value !== 'string' || value.includes('%')) {
    return false;
  }

  let address = value;
  if (address.includes('.')) {
    const lastColon = address.lastIndexOf(':');
    if (lastColon === -1 || !isIPv4Address(address.slice(lastColon + 1))) {
      return false;
    }
    address = `${address.slice(0, lastColon)}:0:0`;
  }

  const compressionMatches = address.match(/::/g) || [];
  if (compressionMatches.length > 1) {
    return false;
  }

  if (compressionMatches.length === 1) {
    const [left, right] = address.split('::');
    const groups = [
      ...(left ? left.split(':') : []),
      ...(right ? right.split(':') : []),
    ];
    return groups.length < 8 && groups.every(isIPv6HexGroup);
  }

  const groups = address.split(':');
  return groups.length === 8 && groups.every(isIPv6HexGroup);
}

function isPrefixLength(value, max) {
  return /^\d+$/.test(value) && Number(value) >= 0 && Number(value) <= max;
}

function isIPAddressOrSubnet(value) {
  if (!helpers.req(value)) {
    return true;
  }
  if (typeof value !== 'string') {
    return false;
  }

  const parts = value.split('/');
  if (parts.length > 2) {
    return false;
  }

  const [address, prefix] = parts;
  const isIPv4 = isIPv4Address(address);
  const isIPv6 = isIPv6Address(address);
  if (prefix === undefined) {
    return isIPv4 || isIPv6;
  }
  return (isIPv4 && isPrefixLength(prefix, 32)) || (isIPv6 && isPrefixLength(prefix, 128));
}

function parseIPv4(address) {
  return address.split('.').reduce((acc, part) => (acc << 8n) | BigInt(part), 0n);
}

function formatIPv4(number) {
  return [24n, 16n, 8n, 0n].map(shift => (number >> shift) & 0xffn).join('.');
}

function parseIPv6(address) {
  if (address.includes('.')) {
    const lastColon = address.lastIndexOf(':');
    const embedded = parseIPv4(address.slice(lastColon + 1));
    address = `${address.slice(0, lastColon)}:${(embedded >> 16n).toString(16)}:${(embedded & 0xffffn).toString(16)}`;
  }
  const [left, right] = address.split('::').map(part => (part ? part.split(':') : []));
  const groups = right === undefined
    ? left
    : [...left, ...Array(8 - left.length - right.length).fill('0'), ...right];
  return groups.reduce((acc, group) => (acc << 16n) | BigInt(`0x${group}`), 0n);
}

function formatIPv6(number) {
  const groups = Array.from({ length: 8 }, (_, i) => ((number >> BigInt(112 - 16 * i)) & 0xffffn).toString(16));
  // Compress the longest run of at least two zero groups (RFC 5952)
  const runs = groups.join(':').match(/\b0(?::0)+\b/g) || [];
  const longest = runs.reduce((acc, run) => (run.length > acc.length ? run : acc), '');
  if (!longest) {
    return groups.join(':');
  }
  const start = groups.findIndex((_, i) => groups.slice(i).join(':').match(/^0(?::0)+\b/)?.[0] === longest);
  const end = start + longest.split(':').length;
  return `${groups.slice(0, start).join(':')}::${groups.slice(end).join(':')}`;
}

/**
 * The network that an address with prefix length belongs to, like
 * `2001:db8::/64` for `2001:db8::1/64`.
 *
 * @returns {string|null} null if the value is not an address with prefix length, or is that network already.
 */
export function enclosingNetwork(value) {
  if (!helpers.req(value) || !isIPAddressOrSubnet(value) || !value.includes('/')) {
    return null;
  }
  const [address, prefix] = value.split('/');
  const isIPv4 = isIPv4Address(address);
  const number = isIPv4 ? parseIPv4(address) : parseIPv6(address);
  const hostBits = BigInt((isIPv4 ? 32 : 128) - Number(prefix));
  const network = (number >> hostBits) << hostBits;
  if (network === number) {
    return null;
  }
  return `${isIPv4 ? formatIPv4(network) : formatIPv6(network)}/${Number(prefix)}`;
}

export const ip4Address = helpers.withParams({ type: 'ip4Address' }, isIPv4Address);
export const ip6Address = helpers.withParams({ type: 'ip6Address' }, isIPv6Address);
export const ipAddressOrSubnet = helpers.withParams({ type: 'ipAddressOrSubnet' }, isIPAddressOrSubnet);
export const noHostBits = helpers.withParams({ type: 'noHostBits' }, value => enclosingNetwork(value) === null);
