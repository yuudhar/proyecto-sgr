#!/usr/bin/env bash
# Hace obligatoria (si) u opcional (no) la verificación en dos pasos para las cuentas internas (v57).
#
#   sudo bash /opt/sgr/app/deploy/al2023/verificacion_obligatoria.sh si
#   sudo bash /opt/sgr/app/deploy/al2023/verificacion_obligatoria.sh no
#
# Cambia SGR_MFA_OBLIGATORIO en /etc/sgr/sgr.env y reinicia el servicio. Antes de hacerla obligatoria revisa las
# cuentas internas que aún no la activan y no tienen un correo real donde recibir el código: esas cuentas no podrían
# entrar. Si hay alguna, pregunta antes de seguir (con --forzar no pregunta).
set -euo pipefail

ENV_FILE=/etc/sgr/sgr.env
APP_DIR=/opt/sgr/app
MODO="${1:-}"
FORZAR="${2:-}"

manage() {
  sudo -u sgr bash -c "set -a; . $ENV_FILE; set +a; cd $APP_DIR && /opt/sgr/venv/bin/python manage.py $*"
}

case "$MODO" in
  si) VALOR=True ;;
  no) VALOR=False ;;
  *) echo "Uso: sudo bash $0 si|no [--forzar]" >&2; exit 2 ;;
esac

if [ "$VALOR" = True ]; then
  manage estado_verificacion
  SIN="$(manage estado_verificacion --contar)"
  if [ "$SIN" != 0 ] && [ "$FORZAR" != "--forzar" ]; then
    echo
    read -rp "Hay $SIN cuenta(s) sin un correo real. ¿Hacerla obligatoria igual? (escribe si): " RESPUESTA
    [ "$RESPUESTA" = si ] || { echo "No se cambió nada."; exit 1; }
  fi
fi

sed -i '/^SGR_MFA_OBLIGATORIO=/d' "$ENV_FILE"
echo "SGR_MFA_OBLIGATORIO=$VALOR" >> "$ENV_FILE"
systemctl restart sgr
echo "Listo: SGR_MFA_OBLIGATORIO=$VALOR y el servicio reiniciado."
