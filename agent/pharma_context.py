from datetime import date

from agent.pharma_mcp_client import PharmaMCPClient


class PharmaContextService:
    """Internal trusted-service context, not a public user API."""

    def __init__(
        self,
        client=None,
        *,
        as_of=None,
        synthetic=False,
    ):

        self.client = (
            client if client is not None
            else PharmaMCPClient()
        )

        if type(synthetic) is not bool:
            raise ValueError("Invalid data mode")

        self.synthetic = synthetic

        self.as_of = (
            date.fromisoformat(as_of).isoformat()
            if as_of is not None
            else date.today().isoformat()
        )

        if synthetic and as_of is None:
            raise ValueError(
                "Synthetic mode requires explicit date"
            )

    def retrieve(self, parsed):

        tools = []

        intent = parsed["intent"]
        gtin = parsed.get("gtin")
        lot = parsed.get("lot_number")

        regions = {
            r.casefold()
            for r in parsed.get("governorates", [])
        }

        def invoke(name, arguments):

            tools.append(name)

            return self.client.call(
                name,
                arguments,
            )

        def result(status, data=None, message=""):

            return {
                "status": status,
                "data": data or {},
                "tools": tools.copy(),
                "synthetic": self.synthetic,
                "as_of": self.as_of,
                "message": message,
                "action_executed": False,
            }

        def clarification(message):

            return result(
                "CLARIFICATION_REQUIRED",
                message=message,
            )

        if parsed.get("requires_clarification", True):

            return clarification(
                "Informations insuffisantes."
            )

        if intent == "CHECK_STOCK":

            if not gtin:
                return clarification(
                    "Precisez le GTIN du medicament."
                )

            data = invoke(
                "get_medicine_stock",
                {
                    "gtin": gtin,
                    "as_of": self.as_of,
                    "synthetic": self.synthetic,
                },
            )

            if data["is_synthetic"] != self.synthetic:
                raise ValueError("Data mode mismatch")

            rows = [
                row
                for row in data["stock_records"]
                if not regions
                or row["governorate"].casefold() in regions
            ]

            data["stock_records"] = rows
            data["reporting_nodes"] = len(rows)

            data["total_stock"] = (
                sum(r["available_stock"] for r in rows)
                if rows else None
            )

            return result(
                "CONTEXT_READY" if rows else "NO_DATA",
                data,
            )

        if intent == "CHECK_SHORTAGE":

            data = invoke(
                "get_critical_shortages",
                {
                    "as_of": self.as_of,
                    "synthetic": self.synthetic,
                },
            )

            if data["is_synthetic"] != self.synthetic:
                raise ValueError("Data mode mismatch")

            rows = [
                row
                for row in data["shortages"]
                if (
                    not regions
                    or row["governorate"].casefold()
                    in regions
                )
                and (
                    not gtin
                    or row["gtin"] == gtin
                )
            ]

            if any(
                row["is_synthetic"] != self.synthetic
                for row in rows
            ):
                raise ValueError("Mixed data modes")

            filtered = bool(regions or gtin)

            output = {
                "shortages": rows,
                "shortage_count": len(rows),
                "national_analyzed_series":
                    data["analyzed_series"],
                "national_unavailable_series_count":
                    len(data["unavailable_series"]),
                "horizon_hours": data["horizon_hours"],
                "scenario": data["scenario"],
                "coverage_filtered": filtered,
                "is_synthetic": self.synthetic,
            }

            if data["analyzed_series"] == 0:
                status = "NO_DATA"

            elif rows:
                status = "CONTEXT_READY"

            elif filtered or data["unavailable_series"]:
                status = "COVERAGE_UNCONFIRMED"

            else:
                status = "CONTEXT_READY"

            return result(status, output)

        if intent in (
            "VERIFY_BATCH",
            "CHECK_COLD_CHAIN",
        ):

            if not gtin or not lot:
                return clarification(
                    "Precisez le GTIN et le numero de lot."
                )

            batch = invoke(
                "verify_medicine_batch",
                {
                    "gtin": gtin,
                    "lot_number": lot,
                    "as_of": self.as_of,
                },
            )

            if not batch["registered"]:
                return result("NO_DATA", batch)

            if (
                regions
                and batch["governorate"].casefold()
                not in regions
            ):
                return result("NO_DATA")

            if intent == "VERIFY_BATCH":

                batch["expired"] = (
                    date.fromisoformat(
                        batch["expiry_date"]
                    )
                    <= date.fromisoformat(self.as_of)
                )

                return result(
                    "CONTEXT_READY",
                    batch,
                )

            alerts = invoke(
                "get_cold_chain_alerts",
                {
                    "batch_id": batch["batch_id"],
                    "limit": 20,
                },
            )

            return result(
                "CONTEXT_READY",
                {
                    "batch": batch,
                    "cold_chain": alerts,
                    "historical_alerts_only": True,
                },
            )

        if intent == "REQUEST_TRANSFER":

            return result(
                "PENDING_HUMAN_REVIEW",
                message=(
                    "Transfert non execute. "
                    "Policy Gate requis."
                ),
            )

        return clarification(
            "Intention inconnue ou ambigue."
        )
