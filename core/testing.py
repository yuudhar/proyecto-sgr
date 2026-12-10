from django.contrib.auth.models import Group, Permission, User
from django.test import TestCase

from accounts.models import UserProfile
from core.datos_prueba import cargar_datos_prueba
from core.entry_rules import portal_today  # noqa: F401  (las pruebas lo importan desde aquí)
from operations.models import Activity
from organization.models import Delegation, Item, Officer

PASSWORD = "Hola123!"

# v56: clave fija de la app autenticadora para las pruebas que entran por el formulario.
MFA_TEST_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


def mfa_code(user, secret=None):
    """El código que mostraría la app ahora. Olvida el último código usado para poder entrar varias veces seguidas."""
    from core import mfa

    if secret is None:
        profile = mfa.profile_of(user)
        secret = profile.mfa_secret if profile and profile.mfa_secret else MFA_TEST_SECRET
    mfa.forget_used(user, secret)
    return mfa.code_at(secret)


def enroll_mfa(user, secret=MFA_TEST_SECRET):
    from core import mfa

    return mfa.activate(user, secret)


def post_login(client, data, path=None, follow=False):
    """Ingreso por el formulario completo: usuario y contraseña y, si se pide, el código de la app (v56).

    Si la cuenta aún no activa la verificación en dos pasos, se le activa con la clave de prueba.
    """
    from django.urls import reverse

    from core import mfa

    response = client.post(path or reverse("core:login"), data)
    if response.status_code == 302 and response["Location"] == reverse("core:mfa"):
        user = User.objects.get(pk=client.session["sgr_mfa_pendiente"]["u"])
        if not mfa.enabled(user):
            enroll_mfa(user)
        response = client.post(reverse("core:mfa"), {"codigo": mfa_code(user)}, follow=follow)
    elif follow and response.status_code == 302:
        response = client.get(response["Location"], follow=True)
    return response


ALL_USERS = ("admin", "matias.cavieres", "matias.quiroz", "coordinacion1", "jefatura1", "consulta1")


class PortalTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cargar_datos_prueba()
        cls.north = Delegation.objects.get(name="Delegación Norte")
        cls.south = Delegation.objects.get(name="Delegación Sur")

    def login_as(self, username):
        user = User.objects.get(username=username)
        self.client.force_login(user)
        return user

    def give_perm(self, user, label):
        app_label, codename = label.split(".")
        user.user_permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))

    def officer(self, institutional_id):
        return Officer.objects.get(institutional_id=institutional_id)

    def activity(self, contact_name):
        return Activity.objects.get(contact_name=contact_name)

    def menu_labels(self, response):
        labels = {item.label for item in response.context["menu_top"]}
        for group in response.context["menu_groups"]:
            labels.update(item.label for item in group.items)
        return labels

    def activity_data(self, **changes):
        data = {
            "date": portal_today().isoformat(),
            "item": Item.objects.get(name="Visita Domiciliaria").pk,
            "service": "",
            "beneficiary": "",
            "contact_name": "Rosa Prueba",
            "phone": "",
            "request_description": "Consulta de prueba.",
            "action_taken": "",
            "status": Activity.Status.REGISTERED,
            "delegation": self.north.pk,
            "author_officer": self.officer("F-1001").pk,
        }
        data.update(changes)
        return data

    def intake_data(self, **changes):
        data = {
            "requester": "Rosa Prueba",
            "phone": "",
            "attention_type": Item.objects.get(name="Atención Social").pk,
            "item": Item.objects.get(name="Visita Domiciliaria").pk,
            "service": "",
            "request_description": "Consulta de prueba.",
            "action_taken": "",
        }
        data.update(changes)
        return data

    def make_user(self, username, groups=(), officer=None):
        user = User.objects.create_user(username, password=PASSWORD)
        for name in groups:
            user.groups.add(Group.objects.get(name=name))
        if officer is not None:
            UserProfile.objects.create(user=user, officer=officer, status=UserProfile.Status.ACTIVE)
        return user

    def activity_form_data(self, activity, **changes):
        data = {
            "date": activity.date.isoformat(),
            "item": activity.item_id,
            "service": activity.service_id or "",
            "beneficiary": activity.beneficiary_id or "",
            "contact_name": activity.contact_name,
            "phone": activity.phone or "",
            "request_description": activity.request_description,
            "action_taken": activity.action_taken or "",
            "status": activity.status,
            "delegation": activity.delegation_id,
            "author_officer": activity.author_officer_id,
        }
        if activity.requires_visit:
            data["requires_visit"] = "on"
        if activity.added_to_pipeline:
            data["added_to_pipeline"] = "on"
        data.update(changes)
        return data
