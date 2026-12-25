"""Règles d'admission : quel niveau donne accès à quel cycle et à quelle spécialité."""

_L1 = ["ECONOMIE", "WEB", "RESEAUX"]
_L3 = _L1 + ["APPLICATIONS"]
_APRES_LICENCE = {"LICENCE": _L3, "INGENIEUR": [], "MASTER": []}

ACCES = {
    "BAC": {"LICENCE": _L1},
    "BAC1": {"LICENCE": _L1},
    "BAC2": {"LICENCE": _L3},
    "LICENCE": _APRES_LICENCE,
    "MASTER": _APRES_LICENCE,
}


def erreurs_acces(niveau, cycle, specialite):
    """Retourne {champ: message} pour un choix impossible, ou {} si tout est cohérent."""
    cycles = ACCES.get(niveau, {})
    if cycle not in cycles:
        return {"cycle": "Ce cycle n'est pas accessible avec votre niveau d'études."}
    specialites = cycles[cycle]
    if specialites and not specialite:
        return {"specialite": "Choisissez une spécialité pour le cycle licence."}
    if specialite and specialite not in specialites:
        return {"specialite": "Cette spécialité n'est pas accessible avec ce niveau et ce cycle."}
    return {}
