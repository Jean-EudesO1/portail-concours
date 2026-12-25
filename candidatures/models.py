import secrets
import unicodedata
import uuid
from pathlib import Path

from django.db import models
from django.urls import reverse
from django.utils import timezone

# Sans 0/O ni 1/I/L, pour être dicté ou recopié sans erreur.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def sans_accents(texte):
    """« Aké » et « AKE » deviennent « ake », quelle que soit la base de données."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower()


class Candidature(models.Model):
    class Niveau(models.TextChoices):
        BAC = "BAC", "Baccalauréat"
        BAC1 = "BAC1", "Bac + 1"
        BAC2 = "BAC2", "Bac + 2"
        LICENCE = "LICENCE", "Licence"
        MASTER = "MASTER", "Master"

    class Cycle(models.TextChoices):
        LICENCE = "LICENCE", "Cycle licence"
        INGENIEUR = "INGENIEUR", "Cycle ingénieur"
        MASTER = "MASTER", "Cycle master"

    class Specialite(models.TextChoices):
        ECONOMIE = "ECONOMIE", "Économie numérique"
        WEB = "WEB", "Web et images numériques"
        RESEAUX = "RESEAUX", "Réseaux et télécommunications"
        APPLICATIONS = "APPLICATIONS", "Développement d'applications (3e année)"

    class Statut(models.TextChoices):
        RECUE = "RECUE", "Reçue"
        INCOMPLETE = "INCOMPLETE", "À compléter"
        COMPLETE = "COMPLETE", "Complète"
        ACCEPTEE = "ACCEPTEE", "Acceptée"
        REFUSEE = "REFUSEE", "Refusée"

    # Adresse secrète du dossier : on ne peut pas passer d'un candidat à un autre en changeant un numéro.
    jeton = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    numero = models.CharField("numéro de dossier", max_length=20, unique=True, editable=False)
    # Mode démonstration : identifiant du visiteur à qui appartient ce dossier.
    demo_id = models.CharField(max_length=36, blank=True, default="", db_index=True, editable=False)

    nom = models.CharField(max_length=100)
    prenom = models.CharField("prénom", max_length=100)
    email = models.EmailField("adresse email")
    telephone = models.CharField("téléphone", max_length=20)
    date_naissance = models.DateField("date de naissance")
    lieu_naissance = models.CharField("lieu de naissance", max_length=100)

    niveau = models.CharField("niveau d'études", max_length=10, choices=Niveau)
    etablissement = models.CharField("établissement d'origine", max_length=200)
    cycle = models.CharField("cycle souhaité", max_length=10, choices=Cycle)
    specialite = models.CharField("spécialité", max_length=15, choices=Specialite, blank=True)

    statut = models.CharField(max_length=10, choices=Statut, default=Statut.RECUE, db_index=True)
    cree_le = models.DateTimeField("déposée le", default=timezone.now, db_index=True)

    # Rempli à l'enregistrement, pour chercher sans tenir compte des accents ni des majuscules.
    recherche = models.TextField(editable=False, default="")

    class Meta:
        ordering = ["-cree_le"]
        constraints = [models.UniqueConstraint(fields=["email", "demo_id"], name="un_dossier_par_email")]

    def __str__(self):
        return f"{self.numero} {self.nom_complet}"

    def save(self, *args, **kwargs):
        if not self.numero:
            annee = timezone.localdate().year
            while True:
                self.numero = f"ELN-{annee}-" + "".join(secrets.choice(ALPHABET) for _ in range(6))
                if not Candidature.objects.filter(numero=self.numero).exists():
                    break
        if not kwargs.get("update_fields"):
            self.recherche = sans_accents(f"{self.nom} {self.prenom} {self.email} {self.numero}")
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("dossier", args=[self.jeton])

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    @property
    def initiales(self):
        return f"{self.prenom[:1]}{self.nom[:1]}".upper()

    @property
    def decidee(self):
        return self.statut in {self.Statut.ACCEPTEE, self.Statut.REFUSEE}

    def pieces(self):
        """Toutes les pièces attendues, avec le document fourni ou None."""
        fournis = {d.type: d for d in self.documents.all()}
        return [
            {
                "type": t,
                "libelle": t.label,
                "obligatoire": t in Document.OBLIGATOIRES,
                "document": fournis.get(t),
            }
            for t in Document.Type
        ]

    def pieces_manquantes(self):
        return [p for p in self.pieces() if p["obligatoire"] and not p["document"]]

    def changer_statut(self, statut, note="", auteur=""):
        self.statut = statut
        self.save(update_fields=["statut"])
        return self.evenements.create(statut=statut, note=note, auteur=auteur)


def chemin_document(document, nom_original):
    """Nom aléatoire : ni le nom du candidat ni celui du fichier n'apparaissent sur le disque."""
    return f"{document.candidature.jeton}/{uuid.uuid4().hex}{Path(nom_original).suffix.lower()}"


class Document(models.Model):
    class Type(models.TextChoices):
        PHOTO = "PHOTO", "Photo d'identité"
        NAISSANCE = "NAISSANCE", "Extrait de naissance"
        DIPLOME = "DIPLOME", "Diplôme ou attestation"
        NATIONALITE = "NATIONALITE", "Certificat de nationalité"
        MOTIVATION = "MOTIVATION", "Lettre de motivation"
        CV = "CV", "CV"

    OBLIGATOIRES = (Type.PHOTO, Type.NAISSANCE, Type.DIPLOME, Type.NATIONALITE, Type.MOTIVATION)

    candidature = models.ForeignKey(Candidature, on_delete=models.CASCADE, related_name="documents")
    type = models.CharField(max_length=12, choices=Type)
    # Vide en mode démonstration : la pièce est seulement simulée.
    fichier = models.FileField(upload_to=chemin_document, blank=True)
    ajoute_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["candidature", "type"], name="une_piece_par_type")]

    def __str__(self):
        return f"{self.get_type_display()} ({self.candidature.numero})"


class Evenement(models.Model):
    candidature = models.ForeignKey(Candidature, on_delete=models.CASCADE, related_name="evenements")
    statut = models.CharField(max_length=10, choices=Candidature.Statut)
    note = models.CharField("message au candidat", max_length=300, blank=True)
    auteur = models.CharField(max_length=150, blank=True)
    date = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["date", "id"]
