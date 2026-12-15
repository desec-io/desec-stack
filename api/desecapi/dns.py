import re
import struct
from ipaddress import IPv6Address

import dns
import dns.dnssec
import dns.flags
import dns.message
import dns.name
import dns.query
import dns.rdtypes.ANY.CERT
import dns.rdtypes.ANY.CNAME
import dns.rdtypes.ANY.LOC
import dns.rdtypes.ANY.MX
import dns.rdtypes.ANY.NS
import dns.rdtypes.IN.AAAA
import dns.rdtypes.IN.SRV
import dns.rdtypes.svcbbase
import dns.rdtypes.txtbase


def _strip_quotes_decorator(func):
    return lambda *args, **kwargs: func(*args, **kwargs)[1:-1]


# Ensure that dnspython agrees with pdns' expectations for SVCB / HTTPS parameters.
# WARNING: This is a global side-effect. It can't be done by extending a class, because dnspython hardcodes the use of
# their dns.rdtypes.svcbbase.*Param classes in the global dns.rdtypes.svcbbase._class_for_key dictionary. We either have
# to globally mess with that dict and insert our custom class, or we just mess with their classes directly.
dns.rdtypes.svcbbase.ALPNParam.to_text = _strip_quotes_decorator(
    dns.rdtypes.svcbbase.ALPNParam.to_text
)
dns.rdtypes.svcbbase.IPv4HintParam.to_text = _strip_quotes_decorator(
    dns.rdtypes.svcbbase.IPv4HintParam.to_text
)
dns.rdtypes.svcbbase.IPv6HintParam.to_text = _strip_quotes_decorator(
    dns.rdtypes.svcbbase.IPv6HintParam.to_text
)
dns.rdtypes.svcbbase.MandatoryParam.to_text = _strip_quotes_decorator(
    dns.rdtypes.svcbbase.MandatoryParam.to_text
)
dns.rdtypes.svcbbase.PortParam.to_text = _strip_quotes_decorator(
    dns.rdtypes.svcbbase.PortParam.to_text
)


@dns.immutable.immutable
class CERT(dns.rdtypes.ANY.CERT.CERT):
    def to_text(self, origin=None, relativize=True, **kw):
        certificate_type = str(
            self.certificate_type
        )  # upstream implementation calls _ctype_to_text
        algorithm = str(
            self.algorithm
        )  # upstream implementation calls dns.dnssec.algorithm_to_text
        return (
            f"{certificate_type} {self.key_tag:d} {algorithm} "
            f"{dns.rdata._base64ify(self.certificate, **kw)}"
        )


@dns.immutable.immutable
class AAAA(dns.rdtypes.IN.AAAA.AAAA):
    # Convert to hex-only format (don't use "convenient format" for IPv4-mapped addresses)
    # (Workaround for https://github.com/PowerDNS/pdns/issues/15569)
    def to_text(self, origin=None, relativize=True, **kw):
        address = super().to_text(origin, relativize, **kw)
        return IPv6Address._string_from_ip_int(IPv6Address(address)._ip)


@dns.immutable.immutable
class LongQuotedTXT(dns.rdtypes.txtbase.TXTBase):
    """
    A TXT record like RFC 1035, but
    - allows arbitrarily long tokens, and
    - all tokens must be quoted.
    """

    def __init__(self, rdclass, rdtype, strings):
        # Same as in parent class, but with max_length=None. Note that we are calling __init__ from the grandparent.
        super(dns.rdtypes.txtbase.TXTBase, self).__init__(rdclass, rdtype)
        self.strings = self._as_tuple(
            strings, lambda x: self._as_bytes(x, True, max_length=None)
        )

    @classmethod
    def from_text(cls, rdclass, rdtype, tok, origin=None, relativize=True):
        strings = []
        for token in tok.get_remaining():
            token = token.unescape_to_bytes()
            # The 'if' below is always true in the current code, but we
            # are leaving this check in in case things change some day.
            if not token.is_quoted_string():
                raise dns.exception.SyntaxError("Content must be quoted.")
            strings.append(token.value)
        if len(strings) == 0:
            raise dns.exception.UnexpectedEnd
        return cls(rdclass, rdtype, strings)

    def _to_wire(self, file, compress=None, origin=None, canonicalize=False):
        for long_s in self.strings:
            for s in [long_s[i : i + 255] for i in range(0, max(len(long_s), 1), 255)]:
                length = len(s)
                assert length < 256
                file.write(struct.pack("!B", length))
                file.write(s)


def _NameMixin(name_field, *, allow_root, hostname=True):
    pattern = (
        # https://github.com/PowerDNS/pdns/blob/4646277d05f293777a3d2423a3b188ccdf42c6bc/pdns/dnsname.cc#L419
        re.compile(r"^(([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)\.)+$")
        if hostname
        # https://github.com/PowerDNS/pdns/blob/4646277d05f293777a3d2423a3b188ccdf42c6bc/pdns/dnsname.cc#L473
        # with the exception of [/@ :\\]
        else re.compile(r"^(([A-Za-z0-9_*-]+)\.)+$")
    )

    class Mixin:
        def to_text(self, origin=None, relativize=True, **kw):
            name = getattr(self, name_field)
            if (
                not (allow_root and name == dns.name.root)
                and pattern.match(str(name)) is None
            ):
                raise ValueError(f"invalid {name_field}: {name}")
            return super().to_text(origin, relativize, **kw)

    return Mixin


# Bytes that pdns cannot take inside a label of a domain name in record contents:
# its API turns an escaped dot into a label separator, and rejects the others.
# The dot and the space are listed only until
# https://github.com/PowerDNS/pdns/issues/18526 is fixed.
_UNSUPPORTED_LABEL_BYTES = b'. "'


def validate_names(rdata):
    """
    Raises ValueError if the record contains a domain name that pdns cannot store.
    """
    for value in rdata.__getstate__().values():
        if isinstance(value, dns.name.Name) and any(
            byte in label for label in value.labels for byte in _UNSUPPORTED_LABEL_BYTES
        ):
            raise ValueError(
                f"domain name labels must not contain dots, spaces, or quotation marks: {value}"
            )


@dns.immutable.immutable
class CNAME(
    _NameMixin("target", allow_root=True, hostname=False), dns.rdtypes.ANY.CNAME.CNAME
):
    pass


@dns.immutable.immutable
class MX(_NameMixin("exchange", allow_root=True), dns.rdtypes.ANY.MX.MX):
    pass


@dns.immutable.immutable
class NS(_NameMixin("target", allow_root=False), dns.rdtypes.ANY.NS.NS):
    pass


@dns.immutable.immutable
class SRV(_NameMixin("target", allow_root=True), dns.rdtypes.IN.SRV.SRV):
    pass


@dns.immutable.immutable
class LOC(dns.rdtypes.ANY.LOC.LOC):
    def to_text(self, *args, **kwargs):
        text = super().to_text(*args, **kwargs)
        if len(text.split()) == 9:
            # Add missing default-valued fields.
            # Dnspython omits the last three fields (size, hprec, vprec) if they are
            # all set to their default values.  Pdns wants all the fields, all the time.
            text += " 1.00m 10000.00m 10.00m"
        return text


# Authoritative servers are asked directly, with no resolver in between to
# retry, spread the load and remember what is slow, so the budget per attempt is
# the one a resolver gives a single try -- not the one it gives a whole lookup.
AUTHORITATIVE_TIMEOUT = 3


def query_server(address, qname, rdtype):
    """
    Sends a non-recursive query directly to an authoritative server, bypassing
    any resolver, and returns the response. This is how the parent side of a
    delegation is obtained: a resolver only ever hands out the child's copy.

    Raises dns.exception.DNSException or OSError if the server does not answer.
    """
    # With EDNS, so that a referral carrying glue for a dozen nameservers fits
    # into the UDP response instead of costing a TCP round trip on top.
    message = dns.message.make_query(qname, rdtype, use_edns=0, payload=1232)
    message.flags &= ~dns.flags.RD
    response, _ = dns.query.udp_with_fallback(
        message, address, timeout=AUTHORITATIVE_TIMEOUT
    )
    return response
