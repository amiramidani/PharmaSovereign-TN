"""Administrative proposals only: never a custody transfer or execution permit."""
from uuid import UUID
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from agent.pharma_access import resolve_access
from .models import AgentLoopExecution, MedicineBatch, PharmacyNode, StakeholderUser
from .pharma_anchor_service import require_administrator
from .pharma_anchor_serializers import StrictInputSerializer, StrictPositiveIntegerField
from .permissions import IsNationalAdmin


class ProposalInput(StrictInputSerializer):
    execution_id = StrictPositiveIntegerField(min_value=1, max_value=9223372036854775807)
    destination_id = serializers.UUIDField()


class DecisionInput(StrictInputSerializer):
    decision = serializers.ChoiceField(choices=['APPROVE_FOR_REVIEW', 'REJECT'])


def inspect_candidate(execution, destination_id):
    data = execution.parsed_intent_json
    if not isinstance(data, dict) or execution.trigger_source != 'PHARMA_AGENT_REST':
        raise ValueError('Recorded agent execution required')
    if (data.get('intent') != 'REQUEST_TRANSFER' or
        data.get('processing_status') != 'PENDING_HUMAN_REVIEW' or
        data.get('requires_clarification') is not False or
        data.get('synthetic') is not False or data.get('action_executed') is not False):
        raise ValueError('Complete, non-simulation request required')
    if data.get('transfer_id') is not None:
        raise ValueError('Execution already bound to a custody record')
    scope = data.get('request_scope')
    if not isinstance(scope, dict):
        raise PermissionError('Missing requester scope')
    requester = StakeholderUser.objects.get(pk=scope.get('user_id'), is_active=True)
    if requester.role != scope.get('role'):
        raise PermissionError('Requester role changed')
    access = resolve_access(requester)
    if not access.allows_transfer_request():
        raise PermissionError('Requester cannot propose transfer')
    gtin, lot, quantity = (data.get(k) for k in ('gtin', 'lot_number', 'quantity'))
    if not isinstance(gtin, str) or not isinstance(lot, str) or not lot.strip() or type(quantity) is not int or quantity <= 0:
        raise ValueError('Invalid batch or quantity')
    matches = list(MedicineBatch.objects.select_for_update().filter(gtin=gtin, lot_number__iexact=lot)[:2])
    if len(matches) != 1:
        raise ValueError('Batch not uniquely identified')
    batch = matches[0]
    if not access.allows_node(batch.current_node_id):
        raise PermissionError('Source outside requester scope')
    destination = PharmacyNode.objects.get(pk=destination_id)
    regions = data.get('governorates')
    if (not isinstance(regions, list) or len(regions) != 1 or not isinstance(regions[0], str)
        or regions[0].strip().casefold() != destination.governorate.strip().casefold()
        or destination.pk == batch.current_node_id):
        raise ValueError('Invalid destination')
    if batch.expiry_date <= timezone.localdate():
        raise ValueError('Expired batch')
    return {'batch_id': batch.pk, 'source_id': str(batch.current_node_id),
            'destination_id': str(destination.pk), 'requested_quantity': quantity,
            'requester_id': str(requester.pk)}


def public_result(execution, proposal):
    return {'execution_id': execution.pk, **proposal,
            'quantity_verified': False, 'execution_allowed': False,
            'action_executed': False, 'transaction_submitted': False}


@transaction.atomic
def create_proposal(user, execution_id, destination_id):
    actor = require_administrator(user)
    execution = AgentLoopExecution.objects.select_for_update().get(pk=execution_id)
    candidate = inspect_candidate(execution, destination_id)
    data = execution.parsed_intent_json
    old = data.get('custody_proposal')
    if old is not None:
        if not isinstance(old, dict) or any(old.get(k) != v for k, v in candidate.items()):
            raise ValueError('Conflicting proposal')
        return public_result(execution, old), False
    proposal = {**candidate, 'status': 'PENDING_REVIEW', 'created_by': str(actor.pk),
                'created_at': timezone.now().isoformat()}
    execution.parsed_intent_json = {**data, 'custody_proposal': proposal}
    execution.save(update_fields=['parsed_intent_json'])
    return public_result(execution, proposal), True


@transaction.atomic
def decide_proposal(user, execution_id, decision):
    actor = require_administrator(user)
    if decision not in ('APPROVE_FOR_REVIEW', 'REJECT'):
        raise ValueError('Explicit decision required')
    execution = AgentLoopExecution.objects.select_for_update().get(pk=execution_id)
    data = execution.parsed_intent_json
    proposal = data.get('custody_proposal') if isinstance(data, dict) else None
    if not isinstance(proposal, dict) or proposal.get('status') != 'PENDING_REVIEW':
        raise ValueError('Pending proposal required')
    if decision == 'APPROVE_FOR_REVIEW':
        current = inspect_candidate(execution, UUID(proposal['destination_id']))
        if any(proposal.get(k) != v for k, v in current.items()):
            raise ValueError('Proposal evidence changed')
    updated = {**proposal, 'status': 'APPROVED_FOR_REVIEW' if decision == 'APPROVE_FOR_REVIEW' else 'REJECTED',
               'decided_by': str(actor.pk), 'decided_at': timezone.now().isoformat()}
    execution.parsed_intent_json = {**data, 'custody_proposal': updated}
    execution.save(update_fields=['parsed_intent_json'])
    return public_result(execution, updated)


class ProposalView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsNationalAdmin]

    def post(self, request):
        serializer = ProposalInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result, created = create_proposal(request.user, **serializer.validated_data)
        except ObjectDoesNotExist:
            raise NotFound('Proposal references not found')
        except PermissionError as exc:
            raise PermissionDenied(str(exc))
        except (ValueError, TypeError) as exc:
            raise ValidationError(str(exc))
        return Response(result, status=201 if created else 200)


class ProposalDecisionView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsNationalAdmin]

    def post(self, request, execution_id):
        serializer = DecisionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = decide_proposal(request.user, execution_id, **serializer.validated_data)
        except ObjectDoesNotExist:
            raise NotFound('Proposal references not found')
        except PermissionError as exc:
            raise PermissionDenied(str(exc))
        except (ValueError, TypeError) as exc:
            raise ValidationError(str(exc))
        return Response(result)
