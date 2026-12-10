"""Pruebas de la versión 55: API de la app móvil (sesión, compromisos propios y evidencias desde el celular)."""

ESPERADO = {
    "ApiLoginTests": {
        "a_field_officer_gets_a_token_and_their_data": "Un funcionario con permiso de subir evidencias inicia sesión: recibe su token, su nombre y su delegación, y queda en la auditoría.",
        "a_wrong_password_and_an_unknown_user_answer_the_same": "Una clave equivocada y un usuario que no existe responden lo mismo (401), sin decir cuál falló.",
        "five_failed_attempts_block_for_a_while": "Después de cinco intentos fallidos la app queda bloqueada 15 minutos para esa cuenta (429), aunque luego se escriba la clave correcta.",
        "a_reader_cannot_use_the_app": "Una cuenta de Consulta, que no puede subir evidencias, recibe 403 y ningún token.",
        "only_post_is_accepted": "El inicio de sesión solo acepta POST.",
    },
    "ApiTokenTests": {
        "without_a_token_or_with_a_forged_one_it_is_401": "Sin token o con un token inventado la API responde 401.",
        "changing_the_password_invalidates_the_token": "Al cambiar la clave, el token anterior deja de servir.",
        "a_deactivated_account_loses_access": "Una cuenta desactivada pierde el acceso aunque tenga un token vigente.",
        "the_token_expires": "El token vence después de API_TOKEN_HOURS horas.",
        "the_session_cookie_is_not_used": "La API no acepta la sesión de la web: solo el token.",
    },
    "ApiCommitmentTests": {
        "only_own_commitments_are_listed": "La app lista exactamente los compromisos de los que la persona es responsable.",
        "the_detail_shows_its_attention_and_evidence": "El detalle de un compromiso muestra su atención y sus evidencias con su estado.",
        "a_commitment_of_someone_else_is_404": "El compromiso de otra persona responde 404, tanto al verlo como al subirle una evidencia.",
    },
    "ApiEvidenceUploadTests": {
        "a_photo_becomes_a_pending_evidence_with_its_code_and_audit": "Una foto subida desde la app queda como evidencia pendiente de la atención del compromiso, con código EVD-…, autor, metadatos y registro en la auditoría.",
        "a_file_that_is_not_what_it_says_is_refused": "Un archivo que dice ser JPG pero no lo es se rechaza (400) y no se guarda nada.",
        "without_a_file_it_says_so": "Sin archivo, la API pide elegir una foto (400).",
        "a_commitment_without_attention_cannot_receive_evidence": "Un compromiso sin atención no recibe evidencias (409).",
        "the_app_sees_the_approval_made_on_the_web": "Cuando la evidencia se aprueba en la web, la app la ve «Aprobada» con la observación de quien la revisó.",
    },
    "WebLoginLimitTests": {
        "after_five_failures_even_the_right_password_is_refused": "Tras cinco claves equivocadas seguidas, la clave correcta tampoco entra: el ingreso muestra el aviso de demasiados intentos y no se abre la sesión.",
        "the_lock_is_left_in_the_audit_of_the_account": "Al llegar al límite queda «Ingreso bloqueado por intentos fallidos» en la auditoría de la cuenta.",
        "a_right_login_resets_the_counter": "Un ingreso correcto reinicia el contador: cuatro fallos, ingreso, otros cuatro fallos e ingreso funcionan.",
        "another_account_is_not_affected": "El bloqueo es de la cuenta atacada: otra cuenta desde la misma dirección entra sin problema.",
        "the_web_and_the_app_count_separately": "Los fallos en la web no bloquean la app móvil (cada una lleva su propio contador).",
    },
}
