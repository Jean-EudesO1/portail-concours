import re
from datetime import date

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from PIL import Image

from .models import Candidature, Document
from .regles import erreurs_acces

MO = 1024 * 1024
TAILLE_PHOTO = 2 * MO
TAILLE_DOCUMENT = 5 * MO


def valider_piece(type_piece, fichier):
    """Contrôle la taille et le contenu réel du fichier, pas seulement son extension."""
    photo = type_piece == Document.Type.PHOTO
    limite = TAILLE_PHOTO if photo else TAILLE_DOCUMENT
    if fichier.size > limite:
        raise ValidationError(f"Ce fichier dépasse {limite // MO} Mo.")
    nom = fichier.name.lower()
    if photo:
        try:
            image = Image.open(fichier)
            image.verify()
            valide = image.format in {"JPEG", "PNG"} and nom.endswith((".jpg", ".jpeg", ".png"))
        except Exception:  # Pillow lève des erreurs très variées sur un fichier invalide
            valide = False
        message = "La photo doit être une image JPG ou PNG."
    else:
        valide = nom.endswith(".pdf") and fichier.read(5) == b"%PDF-"
        message = "Ce document doit être un fichier PDF."
    fichier.seek(0)
    if not valide:
        raise ValidationError(message)


class PiecesMixin:
    """Ajoute un champ par pièce : un fichier en production, une simple case en démonstration."""

    def ajouter_champs_pieces(self, types):
        self.types_pieces = list(types)
        for t in self.types_pieces:
            nom = f"piece_{t.lower()}"
            if settings.MODE_DEMO:
                self.fields[nom] = forms.BooleanField(label=t.label, required=False)
            else:
                photo = t == Document.Type.PHOTO
                self.fields[nom] = forms.FileField(
                    label=t.label,
                    required=False,
                    help_text="JPG ou PNG, 2 Mo maximum" if photo else "PDF, 5 Mo maximum",
                    widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png" if photo else "application/pdf"}),
                )

    def valider_pieces(self, donnees):
        if settings.MODE_DEMO:
            return
        for t in self.types_pieces:
            nom = f"piece_{t.lower()}"
            if donnees.get(nom):
                try:
                    valider_piece(t, donnees[nom])
                except ValidationError as erreur:
                    self.add_error(nom, erreur)

    def champs_pieces(self):
        return [self[f"piece_{t.lower()}"] for t in self.types_pieces]

    def enregistrer_pieces(self, candidature):
        nombre = 0
        for t in self.types_pieces:
            valeur = self.cleaned_data.get(f"piece_{t.lower()}")
            if valeur:
                Document.objects.create(
                    candidature=candidature, type=t, fichier="" if settings.MODE_DEMO else valeur
                )
                nombre += 1
        return nombre


class CandidatureForm(PiecesMixin, forms.ModelForm):
    class Meta:
        model = Candidature
        fields = [
            "nom", "prenom", "email", "telephone", "date_naissance", "lieu_naissance",
            "niveau", "etablissement", "cycle", "specialite",
        ]
        widgets = {
            "nom": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "prenom": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "telephone": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel", "type": "tel"}),
            "date_naissance": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date", "autocomplete": "bday"}),
        }
        help_texts = {
            "email": "Il servira à retrouver votre dossier.",
            "telephone": "Exemple : 07 00 00 00 00",
            "lieu_naissance": "Ville et pays",
        }

    def __init__(self, *args, demo_id="", **kwargs):
        super().__init__(*args, **kwargs)
        self.demo_id = demo_id
        self.ajouter_champs_pieces(Document.Type)
        for nom, champ in self.fields.items():
            champ.widget.attrs.setdefault("aria-describedby", f"aide_{nom}")
            champ.error_messages["required"] = "Ce champ est obligatoire."

    def clean_nom(self):
        return self.cleaned_data["nom"].strip().upper()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Candidature.objects.filter(email=email, demo_id=self.demo_id).exists():
            raise ValidationError("Un dossier existe déjà avec cet email. Retrouvez-le dans « Suivre mon dossier ».")
        return email

    def clean_telephone(self):
        numero = re.sub(r"[\s.\-()]", "", self.cleaned_data["telephone"])
        if not re.fullmatch(r"(\+|00)?\d{8,15}", numero):
            raise ValidationError("Ce numéro ne semble pas valide. Exemple : 07 00 00 00 00")
        return numero

    def clean_date_naissance(self):
        naissance = self.cleaned_data["date_naissance"]
        aujourdhui = timezone.localdate()
        age = aujourdhui.year - naissance.year - ((aujourdhui.month, aujourdhui.day) < (naissance.month, naissance.day))
        if naissance < date(1930, 1, 1) or age < 14:
            raise ValidationError("Vérifiez votre date de naissance.")
        return naissance

    def clean(self):
        donnees = super().clean()
        if donnees.get("cycle") in {Candidature.Cycle.INGENIEUR, Candidature.Cycle.MASTER}:
            donnees["specialite"] = ""
        if donnees.get("niveau") and donnees.get("cycle") and "specialite" not in self.errors:
            for champ, message in erreurs_acces(
                donnees["niveau"], donnees["cycle"], donnees.get("specialite", "")
            ).items():
                self.add_error(champ, message)
        self.valider_pieces(donnees)
        return donnees

    @property
    def etapes(self):
        champs = [self[n] for n in self.Meta.fields]
        return [
            {"titre": "Vous", "champs": champs[:6]},
            {"titre": "Votre parcours", "champs": champs[6:]},
            {"titre": "Vos pièces", "champs": self.champs_pieces(), "pieces": True},
        ]


class PiecesForm(PiecesMixin, forms.Form):
    """Ajout des pièces qui manquent encore à un dossier."""

    def __init__(self, *args, candidature, **kwargs):
        super().__init__(*args, **kwargs)
        self.ajouter_champs_pieces(p["type"] for p in candidature.pieces() if not p["document"])

    def clean(self):
        donnees = super().clean()
        self.valider_pieces(donnees)
        if not self.errors and not any(donnees.values()):
            raise ValidationError("Choisissez au moins une pièce à ajouter.")
        return donnees


class SuiviForm(forms.Form):
    numero = forms.CharField(label="Numéro de dossier", max_length=20, help_text="Exemple : ELN-2026-7K3QFA")
    email = forms.EmailField(label="Adresse email", help_text="Celle donnée à l'inscription")


class StatutForm(forms.Form):
    statut = forms.ChoiceField(label="Nouveau statut", choices=Candidature.Statut)
    note = forms.CharField(
        label="Message au candidat",
        max_length=300,
        required=False,
        help_text="Facultatif, visible sur son dossier",
        widget=forms.Textarea(attrs={"rows": 3}),
    )
