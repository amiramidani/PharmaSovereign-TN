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