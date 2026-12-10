from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0007_cliente_beneficiario_v33"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="mfa_secret",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Clave compartida con la app autenticadora (base32). Vacía mientras no se active.",
                max_length=64,
                verbose_name="clave de verificación en dos pasos",
            ),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="mfa_enabled_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="verificación en dos pasos activada el"),
        ),
    ]
