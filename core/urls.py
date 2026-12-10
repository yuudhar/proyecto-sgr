from django.urls import path
from django.views.generic import RedirectView

from core import portal_cliente
from core import registry as _mantenedores
from core import views
from core import views_mfa
from core.crud import registry

app_name = "core"

urlpatterns = [
    path("", views.PortalLoginView.as_view(), name="login"),
    path("salir/", views.PortalLogoutView.as_view(), name="logout"),
    path("verificacion/", views_mfa.login_step, name="mfa"),
    path("perfil/verificacion/", views_mfa.manage, name="mfa_manage"),
    path("perfil/", views.profile, name="profile"),
    path("perfil/foto/<int:user_id>/", views.profile_photo, name="profile_photo"),
    path(
        "atencion/",
        views.AtencionView.as_view(crud=registry.get("actividades")),
        name="atencion",
    ),
    path("portal/", portal_cliente.home, name="portal_home"),
    path("portal/atenciones/", portal_cliente.activities, name="portal_activities"),
    path("portal/atenciones/<int:pk>/", portal_cliente.activity, name="portal_activity"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("filas/", views.set_page_size, name="page_size"),
    path("contexto/", views.set_context, name="set_context"),
    path("evidencias/<int:pk>/archivo/", views.evidence_file, name="evidence_file"),
    path("cartas/<int:pk>/respaldo/", views.feedback_file, name="feedback_file"),
    path("directivas/persona/", views.person_by_rut, name="person_by_rut"),
    path("evidencias/validar/", views.validate_list, name="validate_list"),
    path("evidencias/<int:pk>/validar/", views.validate_evidence, name="validate_evidence"),
    path("tablero/delegacion/", views.delegation_board, name="delegation_board"),
    path("agenda/resumen/", views.commitment_summary, name="commitment_summary"),
    path("periodos/agregar-trimestre/", views.quarter_add, name="quarter_add"),
    path("agenda/<int:pk>/cuenta-cliente/", views.client_from_commitment, name="client_from_commitment"),
    path("tablero/recalcular/", views.recalculate_indicators, name="recalculate_indicators"),
    path("resultados/cargos/", views.position_overview, name="position_overview"),
    path("informes/", views.reports, name="reports"),
    path("administracion/", views.administration, name="administration"),
    path(
        "actividades/registrar/",
        RedirectView.as_view(pattern_name="core:actividades_create"),
        name="registrar_actividad",
    ),
    path(
        "evidencias/cargar/",
        RedirectView.as_view(pattern_name="core:evidencias_create"),
        name="cargar_evidencia",
    ),
    path(
        "catalogo/servicios/",
        RedirectView.as_view(pattern_name="core:servicios_list"),
        name="catalogo_servicios",
    ),
    *registry.urls(),
]
