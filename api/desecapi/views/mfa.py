from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAuthenticated
from rest_framework.response import Response

from desecapi import permissions
from desecapi.serializers import (
    AuthenticatedCreateTOTPFactorUserActionSerializer,
    TOTPCodeSerializer,
    TOTPFactorSerializer,
)

from .base import IdempotentDestroyMixin


class TOTPViewSet(IdempotentDestroyMixin, viewsets.ModelViewSet):
    serializer_class = TOTPFactorSerializer
    throttle_scope = "account_management_passive"

    @property
    def permission_classes(self):
        if self.action == "verify":
            return [AllowAny]  # temporary for anonymous activation
        ret = [IsAuthenticated, permissions.HasManageTokensPermission]
        if self.request.method not in SAFE_METHODS and self.action != "verify":
            ret.append(permissions.MFARequiredIfEnabled)
        else:
            ret.append(permissions.IsLoginToken)
        return ret

    def get_queryset(self):
        q = Q(pk__in=[])  # nothing, unless a condition below applies
        if self.request.user.is_authenticated:
            q |= Q(user=self.request.user)
        if self.action == "verify" and self.request.method == "POST":
            # A factor that is not activated yet can be verified by anyone who has its secret
            q |= Q(last_used__isnull=True)
        return self.serializer_class.Meta.model.objects.filter(q)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, include_secret=True)
        serializer.is_valid(raise_exception=True)
        if request.user.mfa_enabled:
            serializer.save(user=request.user)
            headers = self.get_success_headers(serializer.data)
            return Response(
                serializer.data, status=status.HTTP_201_CREATED, headers=headers
            )
        else:
            AuthenticatedCreateTOTPFactorUserActionSerializer.build_and_save(
                user=request.user, name=serializer.validated_data.get("name", "")
            )
            message = "This operation requires confirmation. Please check your mailbox for instructions!"
            return Response(data={"detail": message}, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        new = self.get_object().last_used is None
        if not new:
            # Verifying an activated factor steps up the token of the request. The queryset
            # admits the factor's user only; of their tokens, only login tokens are stepped up.
            if not permissions.IsLoginToken().has_permission(request, self):
                self.permission_denied(
                    request,
                    message=permissions.IsLoginToken.message,
                    code=permissions.IsLoginToken.code,
                )

        serializer = TOTPCodeSerializer(
            data=request.data, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)

        if not new:  # don't step up during activation
            request.auth.mfa = True  # Step-up token
            request.auth.save()

        message = (
            "Your TOTP token has been activated!" if new else "The code was correct."
        )
        return Response({"detail": message})
