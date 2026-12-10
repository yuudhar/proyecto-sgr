# Política de conservación de datos (RNF-009)

El SGR guarda datos personales de vecinos (nombre, RUT, teléfono y dirección de beneficiarios, contactos de las atenciones y directivos de organizaciones) y de funcionarios. La Ley 19.628 sobre protección de la vida privada pide que esos datos se usen solo para lo que se recogieron y que se eliminen o bloqueen cuando dejan de ser necesarios. Esta política fija cuánto tiempo se guarda cada tipo de dato y qué se hace al cumplirse el plazo.

## Plazos

| Dato | Para qué se guarda | Plazo | Qué se hace al cumplirlo |
|---|---|---|---|
| Atenciones, evidencias, validaciones, compromisos | Son registros de la gestión municipal y la base de los indicadores de cada período | Se conservan; el plazo lo fija el archivo municipal | Nada desde el sistema. Se pueden archivar a mano si corresponde |
| Beneficiarios | Identificar a quién se atendió | `SGR_CONSERVAR_BENEFICIARIOS_ANIOS` años sin atenciones y sin cargo vigente en una organización (0 = sin plazo, lo que viene por omisión hasta que la municipalidad lo defina) | Se archivan: dejan de aparecer en los listados y en los buscadores, pero sus atenciones antiguas siguen completas y se pueden restaurar |
| Registro de auditoría | Saber quién hizo qué y cuándo (ISO/IEC 27001, control 8.15) | Se conserva completo | Nada |
| Sesiones | Mantener abierta la sesión de quien ingresó | Hasta que vencen | Se borran |
| Respaldos | Recuperar la información ante una falla | `BACKUP_KEEP_DAYS` días (14 por omisión) | Los borra el mismo comando `respaldar` |
| Archivos de evidencia y fotos | Respaldar la atención o el perfil | Lo mismo que el registro al que pertenecen | Nada desde el sistema |

El sistema nunca borra un registro con datos personales: lo archiva. Así no se pierde la historia de la atención y el cambio queda en la auditoría. Borrar definitivamente datos de un vecino (por ejemplo, si lo pide ejerciendo su derecho de cancelación) lo decide la municipalidad y lo hace un Super Usuario desde la ficha, donde el sistema solo permite eliminar lo que no tiene atenciones asociadas.

## Cómo se aplica

```bash
python manage.py conservar_datos                       # informa, no cambia nada
python manage.py conservar_datos --aplicar --por admin # borra sesiones vencidas y archiva lo que el plazo permite
```

Sin `--aplicar` el comando solo muestra cuántos registros hay de cada tipo y cuál es su plazo. Con `--aplicar`, cada beneficiario archivado deja una fila en la auditoría con el evento «Registro archivado», la cuenta responsable y el motivo «conservación de datos (RNF-009)». Para deshacerlo se usa **Restaurar** en la ficha del beneficiario (con *Incluir archivados* en el listado).

Se recomienda correrlo una vez al mes, primero sin `--aplicar` para revisar el informe.

## Lo que decide la municipalidad

- El valor de `SGR_CONSERVAR_BENEFICIARIOS_ANIOS` en `/etc/sgr/sgr.env`.
- El plazo de conservación de las atenciones y evidencias según su archivo municipal.
- Quién atiende las solicitudes de acceso, rectificación o cancelación de datos de los vecinos.
