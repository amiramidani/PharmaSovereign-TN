"""Deterministic pharmaceutical intent parsing."""

import re
import unicodedata
from dataclasses import dataclass


def normalize_text(text):

    text = unicodedata.normalize("NFKD", text.casefold())

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    text = text.replace("أ", "ا")
    text = text.replace("إ", "ا")
    text = text.replace("آ", "ا")
    text = text.replace("ـ", "")

    return re.sub(r"\s+", " ", text).strip()


def valid_gtin(code):

    if not re.fullmatch(r"[0-9]{14}", code):
        return False

    checksum = sum(
        int(digit) * (3 if i % 2 == 0 else 1)
        for i, digit in enumerate(reversed(code[:-1]))
    )

    return (-checksum) % 10 == int(code[-1])


@dataclass
class DarjaPharmaIntentParserSkill:

    skill_name: str = "DarjaPharmaIntentParserSkill"

    RULES = {
        "REQUEST_TRANSFER": (
            "transfert", "transfer", "na9el",
            "na9l", "n9al", "ab3eth",
            "نقل", "تحويل", "ابعث",
        ),
        "CHECK_COLD_CHAIN": (
            "temperature", "thermique",
            "cold chain", "chaine du froid",
            "s5ana", "skhana", "berd",
            "حرارة", "تبريد", "سخانة",
        ),
        "VERIFY_BATCH": (
            "lot", "barcode", "code barre",
            "thabetli", "verifier lot",
            "expiration", "perime",
            "دفعة", "صلاحية", "باركود",
        ),
        "CHECK_SHORTAGE": (
            "penurie", "rupture", "shortage",
            "na9s", "na9es", "manque",
            "ma famech", "نقص", "نفاد",
            "ما فماش", "موش موجود",
        ),
        "CHECK_STOCK": (
            "stock", "disponible", "inventory",
            "quantite", "9adech", "9addech",
            "mawjoud", "مخزون", "كمية",
            "موجود", "قداش",
        ),
    }

    REGIONS = {
        "Tunis": ("tunis", "تونس"),
        "Sfax": ("sfax", "صفاقس"),
        "Jendouba": ("jendouba", "جندوبة"),
        "Tataouine": ("tataouine", "تطاوين"),
    }

    def execute(self, text):

        if not isinstance(text, str):
            raise ValueError("Text must be a string")

        if not text.strip() or len(text) > 2000:
            raise ValueError("Invalid text length")

        normalized = normalize_text(text)

        matches = []

        for intent, keywords in self.RULES.items():

            if any(
                re.search(
                    r"(?<!\w)" + re.escape(keyword) + r"(?!\w)",
                    normalized,
                )
                for keyword in keywords
            ):
                matches.append(intent)

        # Resolve domain-specific keyword overlaps.
        effective_matches = list(matches)

        if (
            "CHECK_SHORTAGE" in effective_matches
            and "CHECK_STOCK" in effective_matches
        ):
            effective_matches.remove("CHECK_STOCK")

        if (
            "REQUEST_TRANSFER" in effective_matches
            and "VERIFY_BATCH" in effective_matches
        ):
            effective_matches.remove("VERIFY_BATCH")

        if len(effective_matches) == 1:
            intent = effective_matches[0]
        elif len(effective_matches) > 1:
            intent = "AMBIGUOUS"
        else:
            intent = "UNKNOWN"

        codes = re.findall(
            r"(?<![0-9])[0-9]{14}(?![0-9])",
            normalized,
        )

        codes = list(dict.fromkeys(codes))

        if len(codes) > 1:
            raise ValueError("Multiple GTINs require clarification")

        gtin = codes[0] if codes else None

        if gtin is not None and not valid_gtin(gtin):
            raise ValueError("Invalid GTIN checksum")

        lot = re.search(
            r"\blot[-\s]+([a-z0-9-]+)\b",
            normalized,
        )

        lot_number = None

        if lot and re.search(r"\d", lot.group(1)):
            lot_number = lot.group(1).upper()

            while lot_number.startswith("LOT-LOT-"):
                lot_number = lot_number[4:]

            if not lot_number.startswith("LOT-"):
                lot_number = "LOT-" + lot_number

        regions = [
            region
            for region, aliases in self.REGIONS.items()
            if any(
                re.search(
                    r"(?<!\w)" + re.escape(alias) + r"(?!\w)",
                    normalized,
                )
                for alias in aliases
            )
        ]

        quantities = re.findall(
            r"\b([0-9]{1,8})\s*"
            r"(?:unites?|units?|boites?|علبة|وحدة)\b",
            normalized,
        )

        quantity = None

        if len(quantities) == 1:
            quantity = int(quantities[0])

            if quantity <= 0:
                raise ValueError("Quantity must be positive")

        requires_clarification = (
            intent in ("UNKNOWN", "AMBIGUOUS")
            or len(quantities) > 1
            or (
                intent == "REQUEST_TRANSFER"
                and (gtin is None or quantity is None)
            )
        )

        return {
            "skill": self.skill_name,
            "intent": intent,
            "matched_intents": matches,
            "gtin": gtin,
            "lot_number": lot_number,
            "governorates": regions,
            "quantity": quantity,
            "parser": "RULE_BASED",
            "requires_clarification": requires_clarification,
            "requires_human_review": True,
            "action_executed": False,
        }
