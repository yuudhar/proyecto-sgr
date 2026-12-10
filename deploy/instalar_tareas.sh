#!/usr/bin/env bash
# Instala los temporizadores de la v56: avisos por correo (días hábiles 08:00) y chequeo de monitoreo (cada 10 minutos).
# Se puede correr las veces que haga falta (actualizar.sh lo corre en cada despliegue). Los comandos no envían correos
# mientras SGR_AVISOS_CORREO y SGR_ALERTAS_CORREO estén vacíos en /etc/sgr/sgr.env.
set -euo pipefail

APP_DIR=/opt/sgr/app

for unidad in sgr-avisos.service sgr-avisos.timer sgr-vigilar.service sgr-vigilar.timer; do
  install -m 644 "$APP_DIR/deploy/$unidad" "/etc/systemd/system/$unidad"
done
systemctl daemon-reload
systemctl enable --now sgr-avisos.timer sgr-vigilar.timer
systemctl list-timers sgr-avisos.timer sgr-vigilar.timer --no-pager
