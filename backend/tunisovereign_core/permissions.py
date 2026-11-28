from rest_framework.permissions import BasePermission

from .models import StakeholderUser


class HasRole(BasePermission):
    """Lets a request in only if the user's role is in allowed_roles."""

    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role in self.allowed_roles)


class IsPharmacist(HasRole):
    allowed_roles = (StakeholderUser.Role.PHARMACIST,)


class IsRegionalAuditor(HasRole):
    allowed_roles = (StakeholderUser.Role.REGIONAL_AUDITOR,)


class IsNationalAdmin(HasRole):
    allowed_roles = (StakeholderUser.Role.NATIONAL_ADMIN,)

class IsAgentService(HasRole):
    allowed_roles = (StakeholderUser.Role.AGENT_SERVICE,)


def scope_queryset(queryset, user, node_field, region_field):
    if not user.is_authenticated:
        return queryset.none()

    if user.role in (
        StakeholderUser.Role.NATIONAL_ADMIN,
        StakeholderUser.Role.AGENT_SERVICE,
    ):
        return queryset

    if user.role == StakeholderUser.Role.REGIONAL_AUDITOR:
        return queryset.filter(
            **{region_field + "__iexact": user.governorate}
        )

    if user.role == StakeholderUser.Role.PHARMACIST:
        if not user.pharmacy_node_id:
            return queryset.none()
        return queryset.filter(
            **{node_field: user.pharmacy_node_id}
        )

    return queryset.none()
