import io
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from candidatures.demo import CANDIDATS, purger
from candidatures.models import Candidature, Document

DOSSIERS = tempfile.mkdtemp()
VALIDE = {
    "nom": "Konan", "prenom": "Aya", "email": "Aya@exemple.org", "telephone": "07 01 02 03 04",
    "date_naissance": "2006-05-04", "lieu_naissance": "Abidjan", "niveau": "BAC",
    "etablissement": "Lycée test", "cycle": "LICENCE", "specialite": "WEB",
}


def photo():
    tampon = io.BytesIO()
    Image.new("RGB", (20, 20), "navy").save(tampon, "PNG")
    return SimpleUploadedFile("moi.png", tampon.getvalue(), "image/png")


def pdf(nom="acte.pdf", contenu=b"%PDF-1.4 test"):
    return SimpleUploadedFile(nom, contenu, "application/pdf")


STOCKAGE_TEST = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(MEDIA_ROOT=DOSSIERS, STORAGES=STOCKAGE_TEST, SECURE_SSL_REDIRECT=False)
class Base(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(DOSSIERS, ignore_errors=True)

    def deposer(self, **modifs):
        return self.client.post(reverse("inscription"), {**VALIDE, **modifs})


@override_settings(MODE_DEMO=False)
class ProductionTests(Base):
    def equipe(self):
        self.client.force_login(get_user_model().objects.create_user("agent", password="x", is_staff=True))

    def test_depot_complet(self):
        r = self.deposer(piece_photo=photo(), piece_naissance=pdf())
        c = Candidature.objects.get()
        self.assertRedirects(r, reverse("dossier", args=[c.jeton]))
        self.assertEqual((c.nom, c.email, c.telephone), ("KONAN", "aya@exemple.org", "0701020304"))
        self.assertEqual(len(c.pieces_manquantes()), 3)
        self.assertNotIn("moi", c.documents.get(type="PHOTO").fichier.name)

    def test_une_erreur_conserve_la_saisie(self):
        r = self.deposer(telephone="12")
        self.assertContains(r, "Konan", status_code=422)
        self.assertContains(r, "Ce numéro ne semble pas valide", status_code=422)
        self.assertFalse(Candidature.objects.exists())

    def test_regles_d_acces(self):
        for modifs in (
            {"cycle": "MASTER", "specialite": ""},
            {"specialite": "APPLICATIONS"},
            {"specialite": ""},
        ):
            self.assertEqual(self.deposer(**modifs).status_code, 422, modifs)
        self.assertEqual(self.deposer(niveau="BAC2", specialite="APPLICATIONS").status_code, 302)

    def test_email_unique_sans_tenir_compte_des_majuscules(self):
        self.deposer()
        self.assertContains(self.deposer(email="AYA@exemple.org"), "existe déjà", status_code=422)

    def test_faux_fichiers_refuses(self):
        for modifs in (
            {"piece_diplome": pdf("virus.pdf", b"MZ executable")},
            {"piece_diplome": pdf("page.html", b"%PDF-1.4")},
            {"piece_photo": SimpleUploadedFile("moi.png", b"<script>", "image/png")},
            {"piece_diplome": pdf(contenu=b"%PDF-" + b"0" * (5 * 1024 * 1024))},
        ):
            self.assertEqual(self.deposer(**modifs).status_code, 422)

    def test_equipe_protegee(self):
        self.deposer(piece_naissance=pdf())
        c = Candidature.objects.get()
        adresses = [
            reverse("equipe_liste"), reverse("equipe_export"), reverse("equipe_detail", args=[c.jeton]),
            reverse("equipe_piece", args=[c.jeton, "NAISSANCE"]),
        ]
        for a in adresses:
            self.assertRedirects(self.client.get(a), f"{reverse('connexion')}?next={a}")
        self.client.force_login(get_user_model().objects.create_user("simple"))
        for a in adresses:
            self.assertEqual(self.client.get(a).status_code, 403)

    def test_piece_telechargee_par_l_equipe(self):
        self.deposer(piece_naissance=pdf())
        c = Candidature.objects.get()
        self.equipe()
        r = self.client.get(reverse("equipe_piece", args=[c.jeton, "NAISSANCE"]))
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertTrue(b"".join(r.streaming_content).startswith(b"%PDF-"))

    def test_completer_un_dossier(self):
        self.deposer(piece_photo=photo(), piece_naissance=pdf(), piece_diplome=pdf(), piece_nationalite=pdf())
        c = Candidature.objects.get()
        c.changer_statut("INCOMPLETE", "Il manque la lettre.")
        self.assertContains(self.client.get(c.get_absolute_url()), "Il manque la lettre.")
        self.client.post(c.get_absolute_url(), {"piece_motivation": pdf()})
        c.refresh_from_db()
        self.assertEqual((c.statut, c.pieces_manquantes()), ("RECUE", []))

    def test_dossier_decide_verrouille(self):
        self.deposer()
        c = Candidature.objects.get()
        c.changer_statut("REFUSEE")
        self.client.post(c.get_absolute_url(), {"piece_cv": pdf()})
        self.assertEqual(c.documents.count(), 0)

    def test_suivi(self):
        self.deposer()
        c = Candidature.objects.get()
        adresse = reverse("suivi")
        self.assertContains(self.client.post(adresse, {"numero": c.numero, "email": "autre@exemple.org"}), "Aucun dossier")
        r = self.client.post(adresse, {"numero": c.numero.lower(), "email": "AYA@exemple.org"})
        self.assertRedirects(r, c.get_absolute_url())
        for _ in range(9):
            r = self.client.post(adresse, {"numero": c.numero, "email": "autre@exemple.org"})
        self.assertContains(r, "Trop d&#x27;essais")

    def test_statut_et_historique(self):
        self.deposer()
        c = Candidature.objects.get()
        self.equipe()
        self.client.post(reverse("equipe_detail", args=[c.jeton]), {"statut": "ACCEPTEE", "note": "Bravo"})
        self.assertEqual([e.statut for e in c.evenements.all()], ["RECUE", "ACCEPTEE"])
        self.assertContains(self.client.get(c.get_absolute_url()), "Bravo")

    def test_export_sans_formule(self):
        self.deposer(prenom="=1+1")
        self.equipe()
        self.assertIn("'=1+1", self.client.get(reverse("equipe_export")).content.decode())

    def test_suppression_efface_les_fichiers(self):
        self.deposer(piece_naissance=pdf())
        chemin = Path(Document.objects.get().fichier.path)
        self.assertTrue(chemin.exists())
        Candidature.objects.all().delete()
        self.assertFalse(chemin.exists())

    def test_entree_demo_fermee(self):
        self.assertEqual(self.client.post(reverse("entrer_demo")).status_code, 404)


@override_settings(MODE_DEMO=True)
class DemoTests(Base):
    def test_aucun_fichier_enregistre(self):
        self.deposer(piece_naissance=pdf(), piece_cv="on")
        self.assertTrue(Document.objects.exists())
        self.assertFalse(any(d.fichier for d in Document.objects.all()))

    def test_visiteurs_isoles(self):
        self.deposer()
        c = Candidature.objects.get()
        autre = self.client_class()
        autre.post(reverse("entrer_demo"))
        page = autre.get(reverse("equipe_liste"))
        self.assertEqual(page.context["page"].paginator.count, len(CANDIDATS))
        self.assertNotContains(page, "KONAN")
        self.assertEqual(autre.get(reverse("equipe_detail", args=[c.jeton])).status_code, 404)

        self.client.post(reverse("entrer_demo"))
        self.assertContains(self.client.get(reverse("equipe_liste")), "KONAN")
        self.client.post(reverse("quitter"))
        self.client.post(reverse("entrer_demo"))
        self.assertEqual(self.client.get(reverse("equipe_liste")).context["page"].paginator.count, len(CANDIDATS) + 1)

    def test_filtres(self):
        self.client.post(reverse("entrer_demo"))
        r = self.client.get(reverse("equipe_liste"), {"cycle": "MASTER", "statut": "REFUSEE", "q": "aké"})
        self.assertEqual(r.context["page"].paginator.count, 1)
        self.assertContains(self.client.get(reverse("equipe_liste"), {"q": "zzz"}), "Aucun dossier ne correspond")

    def test_purge(self):
        self.deposer()
        Candidature.objects.update(cree_le=timezone.now() - timedelta(hours=25))
        purger()
        self.assertFalse(Candidature.objects.exists())

    def test_bandeau(self):
        self.assertContains(self.client.get("/"), "Projet de démonstration")
