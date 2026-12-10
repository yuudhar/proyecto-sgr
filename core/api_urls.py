"""Rutas de la API de la app móvil (v55). Ver core/api.py."""
from django.urls import path

from core import api

urlpatterns = [
    path("sesion/", api.login, name="login"),
    path("yo/", api.me, name="me"),
    path("compromisos/", api.commitments, name="commitments"),
    path("novedades/", api.news, name="news"),
    path("compromisos/<int:pk>/", api.commitment_detail, name="commitment"),
    path("compromisos/<int:pk>/evidencias/", api.upload_evidence, name="upload"),
]
