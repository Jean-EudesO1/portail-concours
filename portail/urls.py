from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [path("", include("candidatures.urls"))]

# L'administration Django n'est pas exposée sur la démonstration publique.
if not settings.MODE_DEMO:
    urlpatterns.append(path("admin/", admin.site.urls))
