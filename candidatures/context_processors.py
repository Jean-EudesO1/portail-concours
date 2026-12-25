from django.conf import settings


def portail(request):
    return {"MODE_DEMO": settings.MODE_DEMO, "ECOLE": "École Lagune du Numérique"}
