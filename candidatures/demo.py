"""Mode démonstration : chaque visiteur reçoit son propre jeu de candidats fictifs.

Ce qu'un visiteur saisit n'est donc jamais visible par un autre, et tout est effacé après 24 heures.
"""
import uuid
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import Candidature, Document, Evenement

CLE_SESSION = "demo_id"
UTILISATEUR = "equipe-demo"
DUREE = timedelta(hours=24)

S = Candidature.Statut
# prénom, nom, naissance, lieu, niveau, établissement, cycle, spécialité, statut, pièces fournies, message
CANDIDATS = [
    ("Awa", "KONATÉ", date(2008, 3, 14), "Bouaké", "BAC", "Lycée des Palmiers", "LICENCE", "WEB", S.RECUE, 6, ""),
    ("Yann", "KOFFI", date(2007, 11, 2), "Abidjan", "BAC", "Lycée du Plateau Vert", "LICENCE", "RESEAUX", S.COMPLETE, 5, "Votre dossier est complet."),
    ("Mariam", "TRAORÉ", date(2004, 6, 21), "Korhogo", "LICENCE", "Institut des Savanes", "INGENIEUR", "", S.ACCEPTEE, 6, "Félicitations, vous êtes admise au cycle ingénieur."),
    ("Serge", "N'GUESSAN", date(2006, 1, 9), "Yamoussoukro", "BAC1", "Université du Lac", "LICENCE", "ECONOMIE", S.INCOMPLETE, 3, "Il manque votre certificat de nationalité et votre lettre de motivation."),
    ("Fatou", "DIABY", date(2005, 8, 30), "Man", "BAC2", "Institut des Montagnes", "LICENCE", "APPLICATIONS", S.RECUE, 5, ""),
    ("Christian", "AKÉ", date(2002, 4, 17), "Grand-Bassam", "LICENCE", "Université du Littoral", "MASTER", "", S.REFUSEE, 5, "Le nombre de places en master est atteint."),
    ("Nadia", "OUATTARA", date(2007, 9, 5), "Daloa", "BAC", "Lycée du Cacaoyer", "LICENCE", "WEB", S.COMPLETE, 6, "Votre dossier est complet."),
    ("Ismaël", "BAMBA", date(2003, 12, 12), "Séguéla", "LICENCE", "Institut des Savanes", "MASTER", "", S.RECUE, 4, ""),
    ("Grâce", "YAO", date(2008, 2, 27), "San-Pédro", "BAC", "Lycée de la Baie", "LICENCE", "RESEAUX", S.INCOMPLETE, 2, "Ajoutez vos pièces manquantes pour que nous étudiions votre dossier."),
    ("Olivier", "TANO", date(2001, 7, 8), "Abengourou", "MASTER", "Université du Lac", "INGENIEUR", "", S.RECUE, 5, ""),
]


def demo_id(request):
    """Identifiant du visiteur en démonstration ; chaîne vide en production."""
    if not settings.MODE_DEMO:
        return ""
    if CLE_SESSION not in request.session:
        request.session[CLE_SESSION] = str(uuid.uuid4())
    return request.session[CLE_SESSION]


def purger():
    return Candidature.objects.exclude(demo_id="").filter(cree_le__lt=timezone.now() - DUREE).delete()


@transaction.atomic
def preparer(identifiant):
    """Crée une seule fois les candidats fictifs d'un visiteur."""
    purger()
    if Candidature.objects.filter(demo_id=identifiant, email__endswith="@exemple.ci").exists():
        return
    maintenant = timezone.now()
    types = list(Document.Type)
    documents, evenements = [], []
    for i, (prenom, nom, naissance, lieu, niveau, etab, cycle, spec, statut, pieces, note) in enumerate(CANDIDATS):
        depot = maintenant - timedelta(hours=1 + 2 * i, minutes=7 * i)
        c = Candidature.objects.create(
            demo_id=identifiant, prenom=prenom, nom=nom, email=f"candidat{i + 1}@exemple.ci",
            telephone=f"07000000{i:02d}", date_naissance=naissance, lieu_naissance=f"{lieu}, Côte d'Ivoire",
            niveau=niveau, etablissement=etab, cycle=cycle, specialite=spec, statut=statut, cree_le=depot,
        )
        documents += [Document(candidature=c, type=t) for t in types[:pieces]]
        evenements.append(Evenement(candidature=c, statut=S.RECUE, date=depot))
        if statut != S.RECUE:
            evenements.append(
                Evenement(candidature=c, statut=statut, note=note, auteur=UTILISATEUR, date=depot + timedelta(minutes=40))
            )
    Document.objects.bulk_create(documents)
    Evenement.objects.bulk_create(evenements)


def utilisateur_demo():
    """Compte partagé sans mot de passe utilisable : on y entre seulement par le bouton de démonstration."""
    utilisateur, cree = get_user_model().objects.get_or_create(
        username=UTILISATEUR, defaults={"is_staff": True, "first_name": "Équipe", "last_name": "démo"}
    )
    if cree:
        utilisateur.set_unusable_password()
        utilisateur.save()
    return utilisateur
