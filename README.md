# Portail de concours

Portail web pour déposer un dossier de concours, suivre son avancement et le traiter côté établissement.

**Voir le site : https://portail-concours.onrender.com** (la première visite peut prendre environ une minute, le temps que l'hébergement gratuit se réveille)

Projet de démonstration : l'« École Lagune du Numérique » et tous les candidats sont fictifs.

![Page d'accueil du portail avec les trois cycles présentés en chemises de couleur](docs/captures/accueil.png)

## Fonctionnalités

**Candidat**
- Formulaire en trois étapes, qui ne propose que les cycles et spécialités ouverts à son niveau
- Récépissé imprimable avec un numéro de dossier
- Suivi avec le numéro et l'email, et ajout des pièces manquantes

**Équipe**
- Liste des dossiers avec recherche (sans tenir compte des accents), filtres et export CSV
- Changement de statut avec un message visible par le candidat, et historique

| Récépissé du candidat | Espace équipe |
| --- | --- |
| ![Récépissé tamponné avec le numéro de dossier](docs/captures/recepisse.png) | ![Liste des dossiers avec filtres et statuts](docs/captures/espace-equipe.png) |

## Sécurité et données personnelles

- Chaque dossier a une adresse aléatoire, impossible à deviner à partir d'un autre dossier.
- Les pièces n'ont pas d'adresse publique : seule l'équipe connectée peut les télécharger.
- Le contenu des fichiers est contrôlé, pas seulement leur extension.
- Les secrets sont lus dans l'environnement et `.env` n'est jamais versionné.
- En mode démonstration, aucun fichier n'est reçu, chaque visiteur ne voit que ses propres essais et tout est effacé après 24 heures, au passage du visiteur suivant dans l'espace équipe.

## Lancer le projet

Prérequis : Python 3.12 ou plus récent. Sous Windows (PowerShell) :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

Le site s'ouvre sur http://127.0.0.1:8000.

Tests : `python manage.py test`

## Configuration

| Variable | Rôle |
| --- | --- |
| `SECRET_KEY` | Obligatoire si `DEBUG` est désactivé |
| `DEBUG` | `1` en développement seulement |
| `MODE_DEMO` | `1` pour la démonstration (par défaut), `0` pour un usage réel |
| `ALLOWED_HOSTS` | Domaines autorisés, séparés par des virgules |
| `DATABASE_URL` | Facultatif, SQLite par défaut (autre base : installer aussi son pilote) |

Avec `MODE_DEMO=0`, créer un compte d'équipe : `python manage.py createsuperuser`.

## Mise en ligne

`render.yaml` configure un hébergement gratuit sur Render : **New > Blueprint**, puis choisir ce dépôt.

## Technologies

Django, HTML, CSS et JavaScript sans framework.
Polices : Familjen Grotesk et Atkinson Hyperlegible Next (licence OFL).

Auteur : Jean-Eudes Aka
