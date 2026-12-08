from dataclasses import dataclass

from tunisovereign_core.models import (
    StakeholderUser,
    PharmacyNode,
    MedicineBatch,
)

from tunisovereign_core.permissions import scope_queryset


@dataclass(frozen=True)
class PharmaAccess:

    user_id: str
    role: str
    node_ids: frozenset
    governorates: frozenset

    def allows_node(self, node_id):

        return str(node_id) in self.node_ids

    def allows_regions(self, regions):

        if not isinstance(regions, list):
            return False

        if any(
            not isinstance(region, str)
            or not region.strip()
            for region in regions
        ):
            return False

        requested = {
            region.strip().casefold()
            for region in regions
        }

        return requested.issubset(
            self.governorates
        )

    def allows_transfer_request(self):

        return self.role in (
            "NATIONAL_ADMIN",
            "PHARMACIST",
        )


def resolve_access(user):

    if not getattr(user, "is_authenticated", False):

        raise PermissionError(
            "Authentication required"
        )

    if user.pk is None:

        raise PermissionError(
            "Unknown account"
        )

    current = (
        StakeholderUser.objects
        .filter(pk=user.pk, is_active=True)
        .first()
    )

    if current is None:

        raise PermissionError(
            "Inactive or unknown account"
        )

    valid_roles = {
        "NATIONAL_ADMIN",
        "REGIONAL_AUDITOR",
        "PHARMACIST",
        "AGENT_SERVICE",
    }

    if current.role not in valid_roles:

        raise PermissionError(
            "Unauthorized role"
        )

    nodes = scope_queryset(
        PharmacyNode.objects.all(),
        current,
        "pk",
        "governorate",
    )

    records = list(
        nodes.values_list("pk", "governorate")
    )

    if not records:

        raise PermissionError(
            "No authorized pharmacy"
        )

    return PharmaAccess(
        user_id=str(current.pk),
        role=current.role,
        node_ids=frozenset(
            str(pk) for pk, region in records
        ),
        governorates=frozenset(
            region.strip().casefold()
            for pk, region in records
        ),
    )


def resolve_scoped_batch(access, gtin=None, lot=None):

    if not gtin and not lot:

        return None

    qs = MedicineBatch.objects.filter(
        current_node_id__in=access.node_ids
    )

    if gtin:

        qs = qs.filter(gtin=gtin)

    if lot:

        qs = qs.filter(lot_number__iexact=lot)

    matches = list(qs[:2])

    if len(matches) != 1:

        return None

    batch = matches[0]

    return {
        "batch_id": batch.pk,
        "gtin": batch.gtin,
        "lot_number": batch.lot_number,
        "pharmacy_node_id": str(
            batch.current_node_id
        ),
        "expiry_date": batch.expiry_date.isoformat(),
    }
