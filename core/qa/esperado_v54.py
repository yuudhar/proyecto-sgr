"""Pruebas de la versión 54: trimestre único para todas las delegaciones y Kanban con arrastrar y soltar."""

ESPERADO = {
    "QuarterScopeTests": {
        "the_same_quarter_rules_for_every_delegation": "Un trimestre rige para todas las delegaciones: la fecha cae en él y el plazo por defecto del tubo de cartas es su último día, sin importar la delegación.",
        "a_date_outside_every_quarter_has_none": "Una fecha que no cae en ningún trimestre no tiene período.",
        "the_next_quarter_is_the_one_that_follows": "El trimestre siguiente es el primero que empieza después de que termina el actual.",
        "archived_quarters_do_not_count": "Un trimestre archivado no rige para ninguna fecha.",
        "the_period_has_no_delegation": "El período ya no tiene delegación y su nombre no la menciona.",
    },
    "QuarterFormTests": {
        "each_quarter_has_its_calendar_dates": "Cada trimestre trae sus fechas de calendario: enero–marzo, abril–junio, julio–septiembre y octubre–diciembre.",
    },
    "QuarterAddTests": {
        "the_list_offers_the_button_to_who_can_add_periods": "El listado de períodos muestra el botón «Agregar trimestre» a quien puede crear períodos.",
        "who_cannot_add_periods_gets_403": "Quien no puede crear períodos recibe 403 en «Agregar trimestre» y no se crea nada.",
        "the_screen_starts_with_this_year_and_does_not_ask_for_delegations": "La pantalla parte con el año actual, no pide delegaciones y dice que el trimestre rige para todas.",
        "a_single_quarter_is_created_for_every_delegation": "Se crea un solo trimestre, para todas las delegaciones, con sus fechas, meta, umbral ámbar y estado.",
        "the_days_are_calculated_when_left_empty": "Si no se escriben los días computables, se calculan solos (lunes a viernes del trimestre).",
        "the_days_written_by_hand_are_kept": "Si se escriben los días computables a mano, se respetan.",
        "more_days_than_the_quarter_has_is_refused": "Más días computables que días del trimestre se rechaza y no se crea nada.",
        "the_amber_threshold_must_be_below_the_goal": "El umbral ámbar debe ser menor que la meta de cumplimiento.",
        "an_overlap_with_another_quarter_is_refused": "Un trimestre que se traslapa con otro período se rechaza con su mensaje y no se crea.",
        "several_quarters_can_be_open_at_the_same_time": "Varios trimestres pueden estar vigentes (abiertos) a la vez, porque no se traslapan.",
        "the_other_parameters_are_copied_from_the_last_quarter": "Los demás parámetros (tope, versión, valores de felicitación y reclamo) se copian del último trimestre.",
        "the_creation_is_audited_once": "La creación queda en la auditoría una sola vez.",
    },
    "PeriodListAndFormTests": {
        "every_delegation_sees_the_same_periods": "Todas las delegaciones ven los mismos períodos en el listado.",
        "the_form_does_not_ask_for_a_delegation": "El formulario de período no tiene el campo delegación.",
        "the_form_refuses_an_overlap_with_any_period": "El formulario rechaza un período que se traslapa con cualquier otro.",
        "a_period_that_does_not_overlap_is_saved": "Un período que no se traslapa se guarda.",
        "the_current_quarter_can_be_edited_while_other_quarters_are_open": "El trimestre actual se edita y se guarda aunque haya otros trimestres vigentes.",
        "two_open_periods_still_cannot_overlap": "Dos períodos vigentes tampoco pueden traslaparse: se rechaza por las fechas.",
        "the_current_period_is_the_one_of_today": "El período actual del sistema es el que contiene la fecha de hoy, aunque haya otro vigente más adelante.",
    },
    "PeriodMergeTests": {
        "quarters_with_the_same_dates_become_one_and_keep_their_goals": "La migración une los trimestres con las mismas fechas en uno solo y sus metas pasan a ese.",
        "the_active_status_is_kept_when_joining": "Si una de las copias estaba vigente, el trimestre que queda pasa a vigente.",
        "the_archived_copy_does_not_win_and_different_dates_are_left_alone": "Una copia archivada no queda como la principal, y los trimestres con fechas distintas no se tocan.",
    },
    "KanbanDragTests": {
        "the_six_boards_with_states_can_be_dragged_by_who_can_change_them": "Los seis tableros con estado (Agenda colectiva, Compromisos, Tubo de cartas, Eventos, Atención y Cambios de trimestre) se pueden arrastrar: muestran el aviso «Arrastra una tarjeta a otra columna» y cargan kanban-dnd.js.",
        "a_reader_cannot_drag_and_does_not_see_the_hint": "Una cuenta de consulta no tiene tarjetas arrastrables ni ve el aviso de arrastrar.",
        "each_column_says_its_state_and_each_card_only_the_states_it_can_reach": "Cada columna indica su estado y cada tarjeta solo puede ir a los estados permitidos desde el suyo (las mismas reglas del servidor), nunca a su misma columna.",
        "each_target_has_the_button_the_drop_uses": "Cada estado al que puede ir una tarjeta tiene su botón en la tarjeta, que es lo que el arrastre usa al soltar.",
    },
    "AttentionMoveTests": {
        "closing_an_attention_from_the_board_also_closes_its_tube_activity": "Cerrar una atención desde el tablero la deja «Cerrada», pasa su actividad del tubo de cartas a «Realizado» y queda en la auditoría.",
        "an_attention_can_go_back_to_in_progress": "Una atención cerrada puede volver a «En proceso» desde el tablero.",
        "a_reader_gets_403_and_the_attention_does_not_change": "Una cuenta de consulta recibe 403 al intentar mover una atención y la atención no cambia.",
        "an_attention_of_another_delegation_cannot_be_moved": "Una atención de otra delegación no se puede mover: responde 404 y no cambia.",
    },
    "QuarterChangeDragTests": {
        "a_pending_request_can_go_to_approved_or_rejected_through_the_form": "Una solicitud pendiente se puede soltar en Aprobada o Rechazada; ambas abren el formulario de resolución en el modal.",
        "the_form_opens_with_the_decision_where_the_card_was_dropped": "Al soltar en Rechazada, el formulario de resolución abre con «Rechazada» ya elegida.",
        "an_unknown_decision_is_ignored": "Un estado desconocido en la dirección se ignora y el formulario abre con el estado actual.",
        "a_decision_cannot_skip_the_form": "Aprobar o rechazar sin pasar por el formulario se rechaza («Ese cambio de estado no está permitido») y la solicitud sigue pendiente.",
        "a_resolved_request_cannot_be_dragged": "Una solicitud ya resuelta no se puede arrastrar.",
    },
}
