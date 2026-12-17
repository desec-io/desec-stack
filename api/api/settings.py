"""
Django settings for desecapi project.
"""

import os
from datetime import timedelta

from django.conf.global_settings import PASSWORD_HASHERS as DEFAULT_PASSWORD_HASHERS

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ["DESECSTACK_API_SECRETKEY"]

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False
if os.environ.get("DESECSTACK_API_DEBUG", "").upper() == "TRUE":
    DEBUG = True

ALLOWED_HOSTS = [
    "api",
    "desec.{}".format(os.environ["DESECSTACK_DOMAIN"]),
    "update.dedyn.{}".format(os.environ["DESECSTACK_DOMAIN"]),
    "update6.dedyn.{}".format(os.environ["DESECSTACK_DOMAIN"]),
]

DEFAULT_EXCEPTION_REPORTER = "desecapi.debug.PayloadExceptionReporter"


# Application definition

INSTALLED_APPS = (
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "desecapi.apps.AppConfig",
    "corsheaders",
    "django_prometheus",
    "django.contrib.postgres",
    "netfields",
    "pgtrigger",
)

MIDDLEWARE = (
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
)

ROOT_URLCONF = "api.urls"

WSGI_APPLICATION = "api.wsgi.application"


DATABASES = {
    "default": {
        "ENGINE": "django_prometheus.db.backends.postgresql",
        "NAME": "desec",
        "USER": "desec",
        "PASSWORD": os.environ["DESECSTACK_DBAPI_PASSWORD_desec"],
        "HOST": "dbapi",
        "CONN_MAX_AGE": 3600,  # don't reconnect to database on each request
    },
}

CACHES = {
    "default": {
        # Django closes cache connections at the end of each request, so this backend
        # reconnects to memcached per request.  Subclassing it with a no-op close()
        # keeps the connection open, should the reconnects ever become noticeable.
        "BACKEND": "django.core.cache.backends.memcached.PyMemcacheCache",
        "LOCATION": "memcached:11211",
        "OPTIONS": {"no_delay": True},
    }
}

# Daily request budgets. The account-wide budget (UserRateThrottle, scope
# "user") is a hard limit on the requests of an authenticated user (or an
# unauthenticated IP address). The per-token budget (TokenRateThrottle, scope
# "token") contains a malfunctioning client at token level, before it can
# exhaust the account-wide budget. It is the default for
# Token.throttle_daily_rate and can be configured per token by the account
# owner; the serializer makes sure it never exceeds the account-wide budget
# on writes, and the throttle caps any remaining out-of-limit values at
# request time.
THROTTLE_DAILY_RATE_ACCOUNT_DEFAULT = 2000
THROTTLE_DAILY_RATE_TOKEN_DEFAULT = 500

# This is necessary because the default is America/Chicago
TIME_ZONE = "UTC"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "DEFAULT_PARSER_CLASSES": ("rest_framework.parsers.JSONParser",),
    "DEFAULT_AUTHENTICATION_CLASSES": ("desecapi.authentication.TokenAuthentication",),
    "DEFAULT_PAGINATION_CLASS": "desecapi.pagination.LinkHeaderCursorPagination",
    "PAGE_SIZE": 500,
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
    "EXCEPTION_HANDLER": "desecapi.exception_handlers.exception_handler",
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.NamespaceVersioning",
    "ALLOWED_VERSIONS": ["v1", "v2"],
    "DEFAULT_THROTTLE_CLASSES": [
        "desecapi.throttling.ScopedRatesThrottle",
        "desecapi.throttling.AccountScopedRatesThrottle",
        "desecapi.throttling.TokenRateThrottle",
        "desecapi.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {  # When changing rate limits, make sure to keep docs/rate-limits.rst consistent
        # ScopedRatesThrottle
        "account_management_active": [
            "3/min"
        ],  # things with side effect, e.g. sending mail or zone creation on signup
        "account_management_passive": [
            "50/min",
            "600/h",
        ],  # things like GET'ing v/* or auth/* URLs, or creating/deleting tokens
        "dyndns": [
            "2/2min"  # allow two for separate IPv4/IPv6 updates
        ],  # dynDNS updates, domain-scoped; anything above 1/min (on avg) is a client misconfiguration
        "dns_api_cheap": [
            "10/s",
            "50/min",
        ],  # DNS API requests that do not involve pdns
        "dns_api_expensive": [
            "10/s",
            "300/min",
            "1000/h",
        ],  # DNS API requests affecting domains as a whole
        "dns_api_per_domain_expensive": [
            "2/s",
            "15/min",
            "100/h",
            "300/d",
        ],  # DNS API requests affecting RRset(s) of a single domain
        "dns_api_per_domain_status_check": [
            "1/min",
            "10/h",
            "30/d",
        ],  # delegation re-checks of a single domain; each queries third-party nameservers
        # AccountScopedRatesThrottle
        "dns_api_status_check": [
            "30/h",
            "100/d",
        ],  # delegation re-checks across an account; bounds its share of the ad-hoc check queue
        # UserRateThrottle
        "user": f"{THROTTLE_DAILY_RATE_ACCOUNT_DEFAULT:d}/d",  # hard limit on requests by a) an authenticated user, b) an unauthenticated IP address
        # TokenRateThrottle
        "token": f"{THROTTLE_DAILY_RATE_TOKEN_DEFAULT:d}/d",  # containment limit on requests through a single API token; applies on top of the account-wide limit
    },
    "NUM_PROXIES": 0,  # Do not use X-Forwarded-For header when determining IP for throttling
}

PASSWORD_HASHER_TOKEN = "desecapi.authentication.TokenHasher"
PASSWORD_HASHERS = DEFAULT_PASSWORD_HASHERS + [PASSWORD_HASHER_TOKEN]

# CORS
# No need to add Authorization to CORS_ALLOW_HEADERS (included by default)
CORS_ALLOW_ALL_ORIGINS = True

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# How and where to send mail
EMAIL_BACKEND = "desecapi.mail_backends.MultiLaneEmailBackend"
EMAIL_HOST = os.environ["DESECSTACK_API_EMAIL_HOST"]
EMAIL_HOST_USER = os.environ["DESECSTACK_API_EMAIL_HOST_USER"]
EMAIL_HOST_PASSWORD = os.environ["DESECSTACK_API_EMAIL_HOST_PASSWORD"]
EMAIL_PORT = os.environ["DESECSTACK_API_EMAIL_PORT"]
EMAIL_USE_TLS = True
EMAIL_MESSAGE_TRANSIENT_ATTRIBUTES = ["connection"]  # not passed through the task queue
DEFAULT_FROM_EMAIL = "deSEC <support@desec.io>"
ADMINS = os.environ["DESECSTACK_API_ADMIN"].split()

DESECSTACK_DOMAIN = os.environ["DESECSTACK_DOMAIN"]

# default NS records
DEFAULT_NS = [name + "." for name in os.environ["DESECSTACK_NS"].strip().split()]
DEFAULT_NS_TTL = int(os.environ["DESECSTACK_NSLORD_DEFAULT_TTL"])

# Delegation checks: where to reach our resolver. (The nameservers a delegation
# is expected to point at are DEFAULT_NS, i.e. the ones we publish.)
UNBOUND_HOST = "unbound"
UNBOUND_PORT = 53
UNBOUND_CONTROL_PORT = 8953

# Public Suffix settings
PSL_RESOLVER = os.environ.get("DESECSTACK_API_PSL_RESOLVER")
LOCAL_PUBLIC_SUFFIXES = {"dedyn.{}".format(os.environ["DESECSTACK_DOMAIN"])}

# PowerDNS-related
NSLORD_PDNS_API = "http://nslord:8081/api/v1/servers/localhost"
NSLORD_PDNS_API_TOKEN = os.environ["DESECSTACK_NSLORD_APIKEY"]
NSMASTER_PDNS_API = "http://nsmaster:8081/api/v1/servers/localhost"
NSMASTER_PDNS_API_TOKEN = os.environ["DESECSTACK_NSMASTER_APIKEY"]
CATALOG_ZONE = "catalog.internal"

# Celery
# see https://docs.celeryproject.org/en/stable/history/whatsnew-4.0.html#latentcall-django-admonition
CELERY_BROKER_URL = "amqp://rabbitmq"
CELERY_TASK_TIME_LIMIT = (
    300  # as zones become larger, AXFR takes longer, this needs to be increased
)
TASK_CONFIG = {  # The first entry is the default queue
    "email_slow_lane": {"rate_limit": "3/m"},
    "email_fast_lane": {"rate_limit": "1/s"},
    "email_immediate_lane": {"rate_limit": None},
}

# pdns accepts request payloads of this size.
PDNS_MAX_BODY_SIZE = 32 * 1024 * 1024

# SEPA direct debit settings
SEPA = {
    "CREDITOR_ID": os.environ["DESECSTACK_API_SEPA_CREDITOR_ID"],
    "CREDITOR_NAME": os.environ["DESECSTACK_API_SEPA_CREDITOR_NAME"],
}

# user management
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
]
MINIMUM_TTL_DEFAULT = int(os.environ["DESECSTACK_MINIMUM_TTL_DEFAULT"])
MAXIMUM_TTL = 86400
AUTH_USER_MODEL = "desecapi.User"
# How many domains an account may hold without having secured any: the floor
# under the headroom in User.effective_limit_domains. The environment variable
# keeps its historical name.
DOMAIN_LIMIT_INSECURE_HEADROOM = int(
    os.environ.get("DESECSTACK_API_LIMIT_USER_DOMAIN_COUNT_DEFAULT", "1")
)
USER_ACTIVATION_REQUIRED = True
VALIDITY_PERIOD_VERIFICATION_SIGNATURE = timedelta(
    hours=int(os.environ.get("DESECSTACK_API_AUTHACTION_VALIDITY", "0"))
)
REGISTER_LPS = bool(int(os.environ.get("DESECSTACK_API_REGISTER_LPS", "1")))

# CAPTCHA
CAPTCHA_VALIDITY_PERIOD = timedelta(hours=24)

# Watchdog
WATCHDOG_SECONDARIES = os.environ.get("DESECSTACK_WATCHDOG_SECONDARIES", "").split()

# Gatekeeper (see gatekeeper/README.md)
GATEKEEPER_API = "http://gatekeeper:8000/"
GATEKEEPER_TIMEOUT = 2

# Prometheus (see https://github.com/korfuri/django-prometheus/blob/master/documentation/exports.md)
#  TODO Switch to PROMETHEUS_METRICS_EXPORT_PORT_RANGE instead of this workaround, which currently necessary to due
#  https://github.com/korfuri/django-prometheus/issues/215
try:
    import uwsgi
except ImportError:
    pass  # not running in uwsgi, e.g. management command
else:
    import prometheus_client

    prometheus_client.values.ValueClass = prometheus_client.values.MultiProcessValue(
        process_identifier=uwsgi.worker_id
    )

if DEBUG and not EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"

if os.environ.get("DESECSTACK_E2E_TEST", "").upper() == "TRUE":
    DEBUG = True
    DOMAIN_LIMIT_INSECURE_HEADROOM = 5000
    USER_ACTIVATION_REQUIRED = False
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
    REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []
