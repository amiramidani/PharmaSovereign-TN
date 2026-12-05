import math


def generate_recommendation(intent, context):

    status = context["status"]
    data = context.get("data", {})

    synthetic = context.get("synthetic", False)

    prefix = (
        "[DEMONSTRATION SYNTHETIQUE] "
        if synthetic else ""
    )

    result = {
        "intent": intent,
        "status": status,
        "synthetic": synthetic,
        "as_of": context.get("as_of"),
        "requires_human_review": True,
        "action_executed": False,
        "findings": [],
        "recommendation": "",
    }

    def finish(message):

        result["recommendation"] = prefix + message
        return result

    if status == "NO_DATA":

        return finish(
            "Aucune donnee disponible. "
            "Impossible de conclure sur le stock "
            "ou le risque pharmaceutique."
        )

    if status == "COVERAGE_UNCONFIRMED":

        return finish(
            "Couverture insuffisante. "
            "L'absence de resultat ne prouve pas "
            "l'absence de penurie."
        )

    if status == "CLARIFICATION_REQUIRED":

        return finish(
            context.get("message")
            or "Veuillez preciser votre demande."
        )

    if status != "CONTEXT_READY":

        return finish(
            "Verification supplementaire necessaire. "
            "Aucune operation autorisee."
        )

    if intent == "CHECK_SHORTAGE":

        rows = data.get("shortages", [])

        for row in rows:

            deficit = float(
                row["forecasted_deficit_24h"]
            )

            if not math.isfinite(deficit) or deficit < 0:
                raise ValueError("Invalid deficit")

            result["findings"].append({
                "gtin": row["gtin"],
                "pharmacy": row["pharmacy"],
                "governorate": row["governorate"],
                "available_stock": row["available_stock"],
                "predicted_demand": row["predicted_demand"],
                "deficit_24h": deficit,
                "forecast_date": row.get("forecast_date"),
                "risk": "PREDICTED_SHORTAGE",
            })

        if rows:

            return finish(
                f"{len(rows)} risque(s) de penurie "
                "identifie(s) a 24 heures parmi "
                "les series analysees. "
                "Etudier un reapprovisionnement "
                "et verifier les stocks des donneurs. "
                "Validation humaine obligatoire."
            )

        return finish(
            "Aucune penurie predite parmi "
            "les series analysees. "
            "Maintenir la surveillance."
        )

    if intent == "CHECK_STOCK":

        total = data.get("total_stock")

        if total is None:

            return finish(
                "Stock non renseigne."
            )

        result["findings"] = data.get(
            "stock_records", []
        )

        if total == 0:

            return finish(
                "Stock disponible nul dans "
                "les etablissements consultes. "
                "Verifier les besoins et "
                "le reapprovisionnement."
            )

        return finish(
            f"Stock disponible : {total} unites "
            "dans les etablissements consultes. "
            "La disponibilite seule ne garantit "
            "pas la couverture de la demande."
        )

    if intent == "VERIFY_BATCH":

        result["findings"] = [data]

        if data.get("expired"):

            return finish(
                "Lot expire. "
                "Ne pas recommander sa distribution. "
                "Demander une verification pharmaceutique."
            )

        if data.get("registered"):

            return finish(
                "Lot enregistre et non expire "
                "selon la date de reference. "
                "Authenticite cryptographique "
                "non confirmee."
            )

        return finish(
            "Enregistrement du lot non confirme."
        )

    if intent == "CHECK_COLD_CHAIN":

        alerts = data.get(
            "cold_chain", {}
        ).get("alerts", [])

        result["findings"] = alerts

        critical = any(
            alert.get("severity") == "CRITICAL"
            or alert.get("thermal_excursion") is True
            for alert in alerts
        )

        if critical:

            return finish(
                "Historique contenant une excursion "
                "thermique critique. "
                "Evaluer la mise en quarantaine "
                "avec un pharmacien."
            )

        if alerts:

            return finish(
                "Anomalies thermiques historiques "
                "identifiees. "
                "Verifier les conditions de conservation."
            )

        return finish(
            "Aucune alerte retournee. "
            "Cela ne garantit pas la conformite "
            "actuelle de la chaine du froid."
        )

    return finish(
        "Demande soumise a une verification humaine."
    )
