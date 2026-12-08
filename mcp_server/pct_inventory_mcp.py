"""
PharmaSovereign-TN - Week 2.
Read-only pharmaceutical inventory MCP server.
"""
import os
import sys
import json
from pathlib import Path
from datetime import date
from uuid import UUID
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.db.models import Max
from mcp.server.fastmcp import FastMCP
from asgiref.sync import sync_to_async
from tunisovereign_core.models import MedicineBatch, MedicineInventorySnapshot, AnomalyAndForecastEvent
from tunisovereign_core.pharma_inventory_service import forecast_inventory
mcp = FastMCP('PCTInventoryMCP')


def restrict_nodes(queryset, field):
    raw = os.environ.get("PHARMA_MCP_NODE_IDS")

    if raw is None:
        return queryset

    values = json.loads(raw)

    if not isinstance(values, list):
        raise ValueError("Invalid MCP access scope")

    node_ids = [UUID(value) for value in values]

    return queryset.filter(
        **{field + "__in": node_ids}
    )


def require_node_access(node_id):
    raw = os.environ.get("PHARMA_MCP_NODE_IDS")

    if raw is not None:
        values = json.loads(raw)

        if str(node_id) not in values:
            raise PermissionError("Access denied")


def validate_gtin(gtin):
    if len(gtin) != 14 or not gtin.isascii() or (not gtin.isdigit()):
        raise ValueError('Invalid GTIN format')
    checksum = sum((int(digit) * (3 if i % 2 == 0 else 1) for i, digit in enumerate(gtin[:-1])))
    if (10 - checksum % 10) % 10 != int(gtin[-1]):
        raise ValueError('Invalid GTIN checksum')
    return gtin

def _sync_get_medicine_stock(gtin: str, as_of: str, synthetic: bool=False) -> dict:
    """Read stock availability for a medicine on a given date."""
    validate_gtin(gtin)
    reference = date.fromisoformat(as_of)
    snapshots = MedicineInventorySnapshot.objects.filter(gtin=gtin, date=reference, is_synthetic=synthetic).select_related('pharmacy_node').order_by('pharmacy_node__name')
    snapshots = restrict_nodes(
        snapshots, "pharmacy_node_id"
    )
    rows = [{'pharmacy_node_id': str(s.pharmacy_node_id), 'pharmacy': s.pharmacy_node.name, 'governorate': s.pharmacy_node.governorate, 'available_stock': s.closing_stock} for s in snapshots]
    return {'gtin': gtin, 'as_of': reference.isoformat(), 'is_synthetic': synthetic, 'stock_records': rows, 'reporting_nodes': len(rows), 'total_stock': sum((r['available_stock'] for r in rows)) if rows else None}

@mcp.tool()
async def get_medicine_stock(gtin: str, as_of: str, synthetic: bool=False) -> dict:
    """Read stock availability for a medicine on a given date."""
    return await sync_to_async(_sync_get_medicine_stock, thread_sensitive=True)(gtin, as_of, synthetic)

def _sync_forecast_medicine_shortage(pharmacy_node_id: str, gtin: str, as_of: str, confirmed_replenishment: int=0, synthetic: bool=False) -> dict:
    """Forecast medicine demand and shortage risk over 24 hours."""
    validate_gtin(gtin)
    node_id = UUID(pharmacy_node_id)
    require_node_access(node_id)
    return forecast_inventory(node_id, gtin, date.fromisoformat(as_of), confirmed_replenishment=confirmed_replenishment, synthetic=synthetic)

@mcp.tool()
async def forecast_medicine_shortage(pharmacy_node_id: str, gtin: str, as_of: str, confirmed_replenishment: int=0, synthetic: bool=False) -> dict:
    """Forecast medicine demand and shortage risk over 24 hours."""
    return await sync_to_async(_sync_forecast_medicine_shortage, thread_sensitive=True)(pharmacy_node_id, gtin, as_of, confirmed_replenishment, synthetic)

def _sync_verify_medicine_batch(gtin: str, lot_number: str, as_of: str) -> dict:
    """Check GS1 checksum, batch registration and expiration."""
    validate_gtin(gtin)
    if not lot_number or len(lot_number) > 32:
        raise ValueError('Invalid lot number')
    reference = date.fromisoformat(as_of)
    batch = restrict_nodes(
        MedicineBatch.objects.filter(
            gtin=gtin,
            lot_number=lot_number,
        ),
        "current_node_id",
    ).select_related("current_node").first()
    if batch is None:
        return {'registered': False, 'gtin_valid': True, 'gtin': gtin, 'lot_number': lot_number}
    return {'registered': True, 'gtin_valid': True, 'batch_id': batch.pk, 'gtin': batch.gtin, 'lot_number': batch.lot_number, 'expiry_date': batch.expiry_date.isoformat(), 'expired': batch.expiry_date <= reference, 'current_node': batch.current_node.name, 'governorate': batch.current_node.governorate, 'cryptographic_authenticity_verified': False}

@mcp.tool()
async def verify_medicine_batch(gtin: str, lot_number: str, as_of: str) -> dict:
    """Check GS1 checksum, batch registration and expiration."""
    return await sync_to_async(_sync_verify_medicine_batch, thread_sensitive=True)(gtin, lot_number, as_of)

def _sync_get_cold_chain_alerts(batch_id: int, limit: int=20) -> dict:
    """Read stored thermal excursions and cold-chain anomalies."""
    if batch_id <= 0:
        raise ValueError('Invalid batch ID')
    if not 1 <= limit <= 100:
        raise ValueError('Limit must be between 1 and 100')
    if not restrict_nodes(
        MedicineBatch.objects.filter(pk=batch_id),
        "current_node_id",
    ).exists():
        raise ValueError('Unknown medicine batch')
    events = AnomalyAndForecastEvent.objects.filter(batch_id=batch_id, source_reading__isnull=False, anomaly_type__in=['THERMAL_EXCURSION', 'COLD_CHAIN_ANOMALY']).select_related('source_reading').order_by('-source_reading__timestamp')[:limit]
    rows = [{'event_id': event.pk, 'reading_id': event.source_reading_id, 'timestamp': event.source_reading.timestamp.isoformat(), 'temperature_c': event.source_reading.temperature_c, 'anomaly_type': event.anomaly_type, 'severity': event.severity, 'thermal_excursion': event.thermal_excursion, 'isolation_forest_score': event.isolation_forest_score, 'rolling_zscore': event.rolling_zscore, 'detection_method': event.detection_method} for event in events]
    return {'batch_id': batch_id, 'returned_alerts': len(rows), 'alerts': rows}

@mcp.tool()
async def get_cold_chain_alerts(batch_id: int, limit: int=20) -> dict:
    """Read stored thermal excursions and cold-chain anomalies."""
    return await sync_to_async(_sync_get_cold_chain_alerts, thread_sensitive=True)(batch_id, limit)

def collect_shortages(as_of, synthetic=False):
    snapshots = MedicineInventorySnapshot.objects.filter(date=as_of, is_synthetic=synthetic).order_by('pharmacy_node_id', 'gtin')
    rows = []
    unavailable = []
    analyzed = 0
    snapshots = restrict_nodes(
        snapshots, "pharmacy_node_id"
    )

    for snapshot in snapshots.iterator():
        try:
            result = forecast_inventory(snapshot.pharmacy_node_id, snapshot.gtin, as_of, synthetic=synthetic)
        except ValueError as exc:
            unavailable.append({'pharmacy_node_id': str(snapshot.pharmacy_node_id), 'gtin': snapshot.gtin, 'reason': str(exc)})
            continue
        analyzed += 1
        if result['shortage_risk']:
            rows.append(result)
    rows.sort(key=lambda row: row['forecasted_deficit_24h'], reverse=True)
    return {'as_of': as_of.isoformat(), 'is_synthetic': synthetic, 'scenario': 'no_confirmed_replenishment', 'horizon_hours': 24, 'analyzed_series': analyzed, 'unavailable_series': unavailable, 'shortage_count': len(rows), 'shortages': rows}

def _sync_get_critical_shortages(as_of: str, synthetic: bool=False) -> dict:
    """Return predicted shortages ranked by estimated deficit."""
    return collect_shortages(date.fromisoformat(as_of), synthetic=synthetic)

@mcp.tool()
async def get_critical_shortages(as_of: str, synthetic: bool=False) -> dict:
    """Return predicted shortages ranked by estimated deficit."""
    return await sync_to_async(_sync_get_critical_shortages, thread_sensitive=True)(as_of, synthetic)

def _sync_critical_shortages_resource() -> str:
    """Expose current real-data shortages to the AI agent."""
    reference = date.today()
    result = collect_shortages(reference, synthetic=False)
    result['data_status'] = 'AVAILABLE' if result['analyzed_series'] > 0 else 'NO_CURRENT_REAL_DATA'
    result['priority_definition'] = 'Ranked by predicted deficit; clinical criticality is not established.'
    return json.dumps(result, ensure_ascii=False, allow_nan=False)

@mcp.resource('pct://medicines/critical-shortages')
async def critical_shortages_resource() -> str:
    """Expose current real-data shortages to the AI agent."""
    return await sync_to_async(_sync_critical_shortages_resource, thread_sensitive=True)()

@mcp.prompt()
def emergency_rebalancing_prompt(gtin: str, as_of: str) -> str:
    """Prepare an evidence-based stock rebalancing analysis."""
    validate_gtin(gtin)
    reference = date.fromisoformat(as_of)
    return f'Analyze medicine {gtin} as of {reference}. Query current inventory and 24-hour forecasts. Identify shortage locations and potential donors. Preserve donor safety stock. Separate synthetic data from real inventory. Do not invent quantities or confirmed deliveries. Check batch expiration and cold-chain status. Recommend transfers for authorized human review. Do not execute inventory or blockchain changes.'

@mcp.resource("pct://medicines/cold-chain-policy")
def cold_chain_policy_resource() -> str:
    """Expose the project's configured cold-chain policy."""
    return json.dumps({
        "temperature_min_c": 2.0,
        "temperature_max_c": 8.0,
        "forecast_horizons_minutes": [15, 30, 60],
        "detection_method": "HYBRID_OR",
        "thermal_excursion_severity": "CRITICAL",
        "human_review_required": True,
        "scope": "Project cold-chain configuration",
        "product_specific_requirements_may_differ": True,
    }, allow_nan=False)


if __name__ == '__main__':
    mcp.run(transport='stdio')
