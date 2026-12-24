.. _rate-limits:

Rate Limits
-----------

API Request Throttling
~~~~~~~~~~~~~~~~~~~~~~

The API implements rate limits to prevent brute force attacks on passwords, to
ensure that the system load remains manageable, to avoid update rejections due
to concurrent DNS updates on the same domain etc.

Rate limits apply per account and are enforced in a sliding-window fashion.
For throttled requests, the server will return status ``429 Too Many
Requests`` and give a human-readable explanation in the response body,
including how long to wait before making another request.  The number of
seconds after which the next request will be allowed is also given by the
``Retry-After`` header.

**Example:** If the rate is 10/min and you make a request every second, the
11th request will be rejected.  You will then have to wait for 50 seconds,
until the first request's age reaches one minute.  At that time, it will be
dropped from the calculation, and you can make another request.  One second
later, and generally every time an old request's age falls out of the
counting interval, you can make another request.

The following table summarizes the rate limits pertaining to various parts of
the API.  When several rates are given, all are enforced at the same time.

+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| Rate limit name                         | Rate     | Affected operations                                                                       |
+=========================================+==========+===========================================================================================+
| ``account_management_active``           | 3/min    | Account activities with external effects (e.g. sending email)                             |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``account_management_passive``          | 50/min   | Account activities with internal effects (e.g. viewing account details, creating a token) |
|                                         |          |                                                                                           |
|                                         | 600/h    |                                                                                           |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``dyndns``                              | 2/2min   | dynDNS updates (per domain)                                                               |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``dns_api_cheap``                       | 10/s     | DNS read operations (e.g. fetching an RRset), except zonefile export                      |
|                                         |          |                                                                                           |
|                                         | 50/min   |                                                                                           |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``dns_api_expensive``                   | 10/s     | Domain creation/deletion, zonefile export                                                 |
|                                         |          |                                                                                           |
|                                         | 300/min  |                                                                                           |
|                                         |          |                                                                                           |
|                                         | 1000/h   |                                                                                           |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``dns_api_per_domain_expensive``        | 2/s      | RRset creation/deletion/modification (per domain).  If you require                        |
|                                         |          | more requests, consider using bulk requests.                                              |
|                                         | 15/min   |                                                                                           |
|                                         |          |                                                                                           |
|                                         | 100/h    |                                                                                           |
|                                         |          |                                                                                           |
|                                         | 300/day  |                                                                                           |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``dns_api_per_domain_status_check``     | 1/min    | Requesting a delegation re-check (per domain)                                             |
|                                         |          |                                                                                           |
|                                         | 10/h     |                                                                                           |
|                                         |          |                                                                                           |
|                                         | 30/day   |                                                                                           |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``dns_api_status_check``                | 30/h     | Requesting a delegation re-check (per account)                                            |
|                                         |          |                                                                                           |
|                                         | 100/day  |                                                                                           |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``token``                               | 500/day  | Any activity through a single API token.  Containment limit so that a runaway             |
|                                         |          | client cannot exhaust the account-wide limit; configurable per token                      |
|                                         |          | (see :ref:`manage-tokens`)                                                                |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+
| ``user``                                | 2000/day | Any activity of a) authenticated users, b) unauthenticated users (by IP)                  |
+-----------------------------------------+----------+-------------------------------------------------------------------------------------------+

Per-Token Containment and Account Recovery
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``user`` limit is account-wide: it applies across all API tokens of an
account. On top of it, the ``token`` limit applies to each API token
individually. A malfunctioning client (e.g., one that ignores ``429``
responses and their ``Retry-After`` instructions) can therefore only
exhaust the budget of the token it uses, without preventing management of
the account through other tokens or the web interface. The per-token limit
can be configured individually for each token (see :ref:`manage-tokens`),
but never beyond the account-wide limit; creating additional tokens cannot
be used to bypass it. Requests made through management tokens (tokens with
``perm_manage_tokens``, e.g. the web interface session) draw from a separate
budget with the same rate, so that accounts which use management tokens can
issue up to twice the account-wide rate in total; this is a deliberate
trade-off in favor of account recoverability (see below).

If the account-wide quota is exhausted, DNS management through the API is
paused until individual requests age out of the 24-hour window. However, the
following remain available at all times:

* Login and account management, including listing and revocation of API
  tokens (for authenticated requests, these operations are subject to the
  ``account_management_*`` limits only; unauthenticated requests also count
  towards the per-IP ``user`` limit),
* DNS management through the web interface: its session tokens draw from a
  separate budget that other API tokens cannot exhaust.

When approximately 70% and 90% of the account-wide quota have been used,
deSEC sends a warning email to the account owner (once per threshold and
24-hour window), so that runaway clients can be identified and stopped
before the account becomes unmanageable.

Throttling of Other Requests
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

There are also rate limits in place for requests that do not get processed by
the API, but are answered directly by the webserver.

Most notably, there is a rate limit of 3 requests per minute for the check IP
services running at ``https://checkip{,v4,v6}.dedyn.io/``.
