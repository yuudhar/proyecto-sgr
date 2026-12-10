"""Pruebas de la versión 57: código por correo antes del QR de la verificación en dos pasos y el paso a obligatoria."""

ESPERADO = {
    "EmailCodeAtLoginTests": {
        "the_qr_is_not_shown_until_the_email_code_is_written": "Después de la contraseña, una cuenta sin la verificación ve «Confirma que eres tú» con su correo enmascarado; no aparece el QR ni la clave, y se envía un correo a la cuenta.",
        "the_right_email_code_shows_the_qr_and_the_app_code_activates_it": "Con el código del correo aparece el QR; con el código de la app se activa, se entra al sistema y se olvida el paso del correo.",
        "a_wrong_email_code_keeps_the_qr_hidden": "Un código del correo equivocado muestra el aviso y el QR sigue oculto.",
        "an_expired_email_code_is_refused": "Un código del correo de hace más de 10 minutos ya no sirve.",
        "five_wrong_email_codes_send_back_to_the_login": "Cinco códigos del correo equivocados devuelven al ingreso y olvidan la cuenta pendiente.",
        "reloading_does_not_send_another_email_and_resend_waits_a_minute": "Recargar la página no envía otro correo; «Enviarme otro código» funciona después de un minuto.",
        "the_code_is_not_stored_in_the_session_nor_in_the_audit": "El código no queda en la sesión ni en la auditoría; la auditoría anota el envío con el correo enmascarado.",
        "an_account_without_email_cannot_see_the_qr": "Una cuenta sin correo ve el aviso para pedir que lo registren y no ve el QR.",
        "if_the_mail_server_fails_the_qr_stays_hidden": "Si el servidor de correo falla, se avisa y el QR no se muestra.",
        "an_account_that_already_has_it_only_writes_the_app_code": "Quien ya la activó no recibe correo: solo escribe el código de su app.",
    },
    "EmailCodeInProfileTests": {
        "activating_from_the_profile_asks_for_the_email_code_first": "En Mi perfil, «Activar» pide primero el código del correo; después se ve el QR y se confirma con la app.",
        "confirming_without_the_email_code_does_nothing": "Confirmar la app sin haber escrito el código del correo no la activa.",
        "changing_the_phone_still_uses_the_current_app_code": "Para cambiar de celular basta el código actual de la app, sin correo.",
    },
    "WithoutEmailStepTests": {
        "without_mail_configured_the_qr_is_shown_directly": "Con el paso del correo apagado, el QR se muestra directo como en la v56.",
        "by_default_it_follows_whether_the_server_has_mail": "Por omisión el paso del correo está activo solo si el servidor tiene EMAIL_HOST.",
    },
    "MandatoryToggleTests": {
        "the_status_command_lists_internal_accounts_without_a_real_email": "estado_verificacion muestra si es obligatoria y lista las cuentas internas sin un correo real.",
        "the_count_ignores_accounts_with_a_real_email_or_already_enrolled": "No cuenta las cuentas con correo real ni las que ya la activaron; los dominios de ejemplo no cuentan como correo real.",
        "the_count_option_prints_only_a_number": "Con --contar escribe solo el número, para el script.",
    },
    "MandatoryScriptTests": {
        "the_script_changes_only_the_setting_restarts_and_checks_accounts_first": "verificacion_obligatoria.sh revisa las cuentas antes de cambiar SGR_MFA_OBLIGATORIO, reinicia el servicio y no lleva contraseñas.",
        "the_env_example_leaves_it_optional_and_quotes_values_with_spaces": "El ejemplo de sgr.env la deja opcional y pone entre comillas los valores con espacios.",
    },
}
