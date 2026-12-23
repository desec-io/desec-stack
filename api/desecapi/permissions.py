from ipaddress import IPv4Network, ip_address

from django.conf import settings
from rest_framework import permissions


class IsActiveUser(permissions.BasePermission):
    """
    Allows access only to activated users.
    """

    def has_permission(self, request, view):
        # Authenticated users can have is_active = None (pending activation). Those are not considered active.
        return request.user and request.user.is_active


class IsAPIToken(permissions.BasePermission):
    """
    Allows access only with API token (.mfa is None).
    """

    message = "API token required."
    code = "api_token_required"

    def has_permission(self, request, view):
        return request.auth.mfa is None


class IsLoginToken(permissions.BasePermission):
    """
    Allows access only with login token (.mfa is not None).

    DRF permission negation is flawed, so ~IsAPIToken does not give the correct behavior:
    https://github.com/encode/django-rest-framework/issues/6598#issuecomment-484824743
    """

    message = "Login token required."
    code = "login_token_required"

    def has_permission(self, request, view):
        return request.auth.mfa is not None


class MFARequiredIfEnabled(permissions.BasePermission):
    """
    Allows access only to when
        - the token is a human token that has passed MFA, or
        - the token is a human token that has not passed MFA, but the user has not enabled MFA at all.
    """

    message = "Multi-factor authentication required."
    code = "mfa_required"

    def has_permission(self, request, view):
        return request.auth.mfa or (
            request.auth.mfa is False and not request.user.mfa_enabled
        )


class MFARequiredIfEnabledOrAPIToken(permissions.OR):
    """
    Allows access to API tokens, and to human tokens as per MFARequiredIfEnabled.
    """

    message = MFARequiredIfEnabled.message
    code = MFARequiredIfEnabled.code

    def __init__(self):
        super().__init__(IsAPIToken(), MFARequiredIfEnabled())


class IsOwner(permissions.BasePermission):
    """
    Custom permission to only allow owners of an object to view or edit it.
    """

    def has_object_permission(self, request, view, obj):
        return obj.owner == request.user


class IsUser(permissions.BasePermission):
    """
    Custom permission to only allow object access for the user associated with it.
    """

    def has_object_permission(self, request, view, obj):
        return obj.user == request.user


class IsTokenUser(permissions.BasePermission):
    """
    Custom permission to only allow object access for the user of the token associated with it.
    """

    def has_object_permission(self, request, view, obj):
        permission = IsUser()
        return permission.has_object_permission(request, view, obj.token)


class IsDomainOwner(permissions.BasePermission):
    """
    Custom permission to only allow owners of a domain to view or edit an object owned by that domain.
    """

    def has_permission(self, request, view):
        return request.user == view.domain.owner


class TokenHasRRsetPermission(permissions.BasePermission):
    """
    Base class for checking whether a token authorizes certain write operations on an RRset. Access is granted if the
    applicable token policy has at least one of the permissions listed in `policy_fields`.
    """

    code = "forbidden"
    message = "Insufficient token permissions."
    policy_fields = ()

    def has_object_permission(self, request, view, obj):
        policy = request.auth.get_policy(obj)

        # Pass if there's no policy, otherwise return the permission
        return (policy is None) or any(
            getattr(policy, field) for field in self.policy_fields
        )


class TokenCanCreateRRset(TokenHasRRsetPermission):
    policy_fields = ("perm_create",)


class TokenCanUpdateRRset(TokenHasRRsetPermission):
    policy_fields = ("perm_update",)


class TokenCanDeleteRRset(TokenHasRRsetPermission):
    policy_fields = ("perm_delete",)


class TokenCanUpdateOrDeleteRRset(TokenHasRRsetPermission):
    """
    For requests that address an existing RRset, but whose payload determines whether it is updated or deleted. The
    specific permission is then checked during validation (see PermissionValidator).
    """

    policy_fields = ("perm_update", "perm_delete")


class AuthTokenCorrespondsToViewToken(permissions.BasePermission):
    """
    Permission to check whether the view kwargs's token_id corresponds to the current token.
    """

    def has_permission(self, request, view):
        return view.kwargs["token_id"] == request.auth.pk


class IsVPNClient(permissions.BasePermission):
    """
    Permission that requires that the user is accessing using an IP from the VPN net.
    """

    message = "Inadmissible client IP."

    def has_permission(self, request, view):
        ip = ip_address(request.META.get("REMOTE_ADDR"))
        return ip in IPv4Network("10.8.0.0/24")


class HasCreateDomainPermission(permissions.BasePermission):
    """
    Permission to check whether a token has "create domain" permission.
    """

    def has_permission(self, request, view):
        return request.auth.perm_create_domain


class HasDeleteDomainPermission(permissions.BasePermission):
    """
    Permission to check whether a token has "delete domain" permission.
    """

    def has_permission(self, request, view):
        return request.auth.perm_delete_domain

    def has_object_permission(self, request, view, obj):
        return request.auth.can_safely_delete_domain(obj)


class HasManageTokensPermission(permissions.BasePermission):
    """
    Permission to check whether a token has "manage tokens" permission.
    """

    def has_permission(self, request, view):
        return request.auth.perm_manage_tokens


class WithinDomainLimit(permissions.BasePermission):
    """
    Permission that requires that the user still has domain limit quota available.
    """

    message = (
        "Domain limit exceeded. The limit grows as you delegate your domains to us "
        "securely (with DNSSEC); we are re-checking yours now. For details, see "
        f"https://desec.{settings.DESECSTACK_DOMAIN}/faq/#domain-limit"
    )
    # Let views recognize this denial; DomainViewSet uses it to schedule a check.
    code = "domain_limit_exceeded"

    def has_permission(self, request, view):
        return request.user.domains.count() < request.user.effective_limit_domains
