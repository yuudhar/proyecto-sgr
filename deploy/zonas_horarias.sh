#!/usr/bin/env bash
# Carga en MariaDB las tablas de zonas horarias (v59). Se puede correr las veces que se quiera.
#
# El SGR guarda las fechas en UTC y muestra la hora de Chile (America/Santiago). Cuando una pantalla filtra un campo
# de fecha y hora por día (Informes, tablero personal), Django le pide a MariaDB la conversión con CONVERT_TZ. Si las
# tablas de zonas horarias están vacías, que es como viene MariaDB en Amazon Linux, CONVERT_TZ devuelve NULL y esos
# filtros no encuentran nada: por ejemplo, el informe mostraba 0 evidencias aprobadas.
#
# Uso: sudo bash deploy/zonas_horarias.sh   (en el servidor donde corre MariaDB, con acceso de root por el socket)
set -euo pipefail
CARGADAS=$(mysql -N -e "SELECT COUNT(*) FROM mysql.time_zone_name" 2>/dev/null) || {
  echo "Aviso: no se pudo entrar a MariaDB como root en este equipo (¿la base está en otro servidor?)." >&2
  echo "       Ahí hay que correr: mariadb-tzinfo-to-sql /usr/share/zoneinfo | mysql mysql" >&2
  exit 0
}
if [ "${CARGADAS:-0}" -eq 0 ]; then
  echo "Cargando las zonas horarias en MariaDB..."
  mariadb-tzinfo-to-sql /usr/share/zoneinfo 2>/dev/null | mysql mysql
fi
PRUEBA=$(mysql -N -e "SELECT CONVERT_TZ('2026-12-11 12:00:00', 'UTC', 'America/Santiago')")
if [ "$PRUEBA" = "NULL" ]; then
  echo "ERROR: MariaDB sigue sin poder convertir a America/Santiago." >&2
  exit 1
fi
echo "Zonas horarias de MariaDB: ok (12:00 UTC = $PRUEBA en Chile)."
