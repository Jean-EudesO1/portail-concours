from django.contrib.auth.views import LoginView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("inscription/", views.inscription, name="inscription"),
    path("suivi/", views.suivi, name="suivi"),
    path("dossier/<uuid:jeton>/", views.dossier, name="dossier"),
    path("equipe/connexion/", LoginView.as_view(redirect_authenticated_user=True), name="connexion"),
    path("equipe/demo/", views.entrer_demo, name="entrer_demo"),
    path("equipe/quitter/", views.quitter, name="quitter"),
    path("equipe/", views.equipe_liste, name="equipe_liste"),
    path("equipe/export.csv", views.equipe_export, name="equipe_export"),
    path("equipe/<uuid:jeton>/", views.equipe_detail, name="equipe_detail"),
    path("equipe/<uuid:jeton>/piece/<str:type_piece>/", views.equipe_piece, name="equipe_piece"),
]
