"""Pruebas de la versión 58: historial de valores de los parámetros con su vigencia (RF-038)."""

ESPERADO = {
    "ParameterHistoryTests": {
        "a_changed_weight_shows_the_previous_and_new_value_who_and_when": "Al cambiar el ponderador de un ítem de cargo, su ficha muestra «Historial de cambios» con el valor anterior, el nuevo, quién lo cambió, la fecha y que el valor nuevo está vigente.",
        "each_value_is_valid_until_the_next_change_of_the_same_field": "Con dos cambios seguidos, el primer valor rige hasta la fecha del segundo cambio y el último queda vigente.",
        "only_this_record_and_only_active_audit_entries_are_shown": "No se mezclan cambios de otro registro ni entradas de auditoría archivadas; sin cambios se dice que no hay cambios guardados desde las pantallas.",
        "creation_and_archive_events_appear_without_field_changes": "La creación del registro aparece en el historial como evento, sin campos cambiados.",
        "the_position_and_period_pages_have_the_history_too": "Las fichas de cargos y de períodos (umbrales y tope) también llevan el historial.",
        "records_that_are_not_parameters_have_no_history_section": "Una atención no es un parámetro: su ficha no lleva la sección de historial.",
        "the_history_follows_the_permission_to_see_the_parameter": "Coordinación ve el historial del ponderador; el perfil Consulta no puede abrir esa ficha (403) y tampoco su historial.",
    },
    "SplitValuesTests": {
        "values_are_split_by_field_names": "«Nombre: Visitas; Ponderador: 20.00» se separa en dos campos.",
        "a_value_with_a_semicolon_inside_stays_whole": "Un valor que tiene «; » adentro no se corta: solo empieza un campo nuevo con el nombre de un campo del modelo.",
        "numbers_are_shown_without_extra_zeros": "Los números se muestran como en la ficha, sin ceros sobrantes: «90.00» queda «90» y «33.50» queda «33.5».",
        "empty_text_gives_no_pairs": "Sin texto no hay campos.",
    },
}
