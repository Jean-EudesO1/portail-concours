import csv

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import demo
from .forms import CandidatureForm, PiecesForm, StatutForm, SuiviForm
from .models import Candidature, Document, sans_accents
from .regles import ACCES

ESSAIS_SUIVI = 8
DELAI_SUIVI = 15 * 60


def equipe_requise(vue):
    @never_cache
    @login_required
    def protegee(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return vue(request, *args, **kwargs)

    return protegee


def candidatures_visibles(request):
    """En démonstration, l'équipe ne voit que les dossiers du visiteur."""
    return Candidature.objects.filter(demo_id=demo.demo_id(request))


# ---- Pages publiques ----


def accueil(request):
    return render(request, "candidatures/accueil.html")


@never_cache
def inscription(request):
    identifiant = demo.demo_id(request)
    form = CandidatureForm(request.POST or None, request.FILES or None, demo_id=identifiant)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                candidature = form.save(commit=False)
                candidature.demo_id = identifiant
                candidature.save()
                form.enregistrer_pieces(candidature)
                candidature.evenements.create(statut=candidature.statut)
        except IntegrityError:
            form.add_error("email", "Un dossier existe déjà avec cet email.")
        else:
            messages.success(request, "Votre dossier est déposé. Notez bien son numéro.")
            return redirect(candidature)
    return render(
        request,
        "candidatures/inscription.html",
        {"form": form, "acces": ACCES},
        status=422 if form.errors else 200,
    )


@never_cache
def dossier(request, jeton):
    candidature = get_object_or_404(Candidature.objects.prefetch_related("documents"), jeton=jeton)
    form = None
    if not candidature.decidee and any(not p["document"] for p in candidature.pieces()):
        form = PiecesForm(request.POST or None, request.FILES or None, candidature=candidature)
        if request.method == "POST" and form.is_valid():
            nombre = form.enregistrer_pieces(candidature)
            candidature = Candidature.objects.get(pk=candidature.pk)
            if candidature.statut == Candidature.Statut.INCOMPLETE and not candidature.pieces_manquantes():
                candidature.changer_statut(Candidature.Statut.RECUE, "Toutes les pièces demandées ont été ajoutées.")
            messages.success(request, "Pièce ajoutée." if nombre == 1 else f"{nombre} pièces ajoutées.")
            return redirect(candidature)
    return render(request, "candidatures/dossier.html", {"c": candidature, "form": form})


@never_cache
def suivi(request):
    form = SuiviForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        numero = form.cleaned_data["numero"].strip().upper()
        cle = f"suivi:{numero}"
        cache.add(cle, 0, DELAI_SUIVI)
        if cache.incr(cle) > ESSAIS_SUIVI:
            form.add_error(None, "Trop d'essais pour ce numéro. Réessayez dans 15 minutes.")
        else:
            candidature = Candidature.objects.filter(
                numero=numero, email=form.cleaned_data["email"].strip().lower()
            ).first()
            if candidature:
                cache.delete(cle)
                return redirect(candidature)
            form.add_error(None, "Aucun dossier ne correspond à ce numéro et à cet email.")
    return render(request, "candidatures/suivi.html", {"form": form})


# ---- Espace équipe ----


@require_POST
def entrer_demo(request):
    if not settings.MODE_DEMO:
        raise Http404
    identifiant = demo.demo_id(request)
    demo.preparer(identifiant)
    login(request, demo.utilisateur_demo(), backend="django.contrib.auth.backends.ModelBackend")
    request.session[demo.CLE_SESSION] = identifiant
    return redirect("equipe_liste")


@require_POST
def quitter(request):
    identifiant = request.session.get(demo.CLE_SESSION)
    logout(request)
    if identifiant and settings.MODE_DEMO:
        request.session[demo.CLE_SESSION] = identifiant
    return redirect("accueil")


def filtrer(request):
    dossiers = candidatures_visibles(request)
    recherche = request.GET.get("q", "").strip()
    statut = request.GET.get("statut", "")
    cycle = request.GET.get("cycle", "")
    for mot in recherche.split():
        dossiers = dossiers.filter(recherche__contains=sans_accents(mot))
    if cycle in Candidature.Cycle.values:
        dossiers = dossiers.filter(cycle=cycle)
    # Les compteurs suivent la recherche et le cycle, mais pas le statut choisi.
    comptes = dict(dossiers.order_by().values_list("statut").annotate(n=Count("id")))
    if statut in Candidature.Statut.values:
        dossiers = dossiers.filter(statut=statut)
    return dossiers, comptes, {"q": recherche, "statut": statut, "cycle": cycle}


@equipe_requise
def equipe_liste(request):
    dossiers, comptes, filtres = filtrer(request)
    onglets = [{"valeur": "", "libelle": "Tous", "n": sum(comptes.values())}] + [
        {"valeur": v, "libelle": libelle, "n": comptes.get(v, 0)} for v, libelle in Candidature.Statut.choices
    ]
    page = Paginator(dossiers.prefetch_related("documents"), 20).get_page(request.GET.get("page"))
    return render(
        request,
        "candidatures/equipe/liste.html",
        {"page": page, "onglets": onglets, "filtres": filtres, "cycles": Candidature.Cycle.choices},
    )


@equipe_requise
def equipe_detail(request, jeton):
    candidature = get_object_or_404(candidatures_visibles(request).prefetch_related("documents"), jeton=jeton)
    form = StatutForm(request.POST or None, initial={"statut": candidature.statut})
    if request.method == "POST" and form.is_valid():
        candidature.changer_statut(
            form.cleaned_data["statut"], form.cleaned_data["note"].strip(), request.user.get_username()
        )
        messages.success(request, f"Statut enregistré : {candidature.get_statut_display().lower()}.")
        return redirect("equipe_detail", jeton=jeton)
    return render(request, "candidatures/equipe/detail.html", {"c": candidature, "form": form})


@equipe_requise
def equipe_piece(request, jeton, type_piece):
    piece = get_object_or_404(
        Document, candidature__in=candidatures_visibles(request), candidature__jeton=jeton, type=type_piece
    )
    if not piece.fichier:
        raise Http404
    extension = piece.fichier.name.rsplit(".", 1)[-1]
    return FileResponse(
        piece.fichier.open("rb"),
        as_attachment=True,
        filename=f"{piece.candidature.numero}-{piece.type.lower()}.{extension}",
    )


def cellule(valeur):
    """Empêche un tableur d'exécuter une formule saisie par un candidat."""
    texte = str(valeur)
    return f"'{texte}" if texte[:1] in "=+-@\t\r" and texte else texte


@equipe_requise
def equipe_export(request):
    dossiers, _, _ = filtrer(request)
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="candidatures-{timezone.localdate()}.csv"'
    reponse.write("\ufeff")  # accents corrects dans Excel
    sortie = csv.writer(reponse, delimiter=";")
    sortie.writerow(["Numéro", "Nom", "Prénom", "Email", "Téléphone", "Niveau", "Cycle", "Spécialité", "Statut", "Déposée le"])
    for c in dossiers:
        sortie.writerow(
            cellule(v)
            for v in (
                c.numero, c.nom, c.prenom, c.email, c.telephone, c.get_niveau_display(), c.get_cycle_display(),
                c.get_specialite_display(), c.get_statut_display(), timezone.localtime(c.cree_le).strftime("%d/%m/%Y %H:%M"),
            )
        )
    return reponse
