#!/usr/bin/env bash
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Ejecútalo con sudo: sudo bash $0 ..." >&2; exit 1; }
REPO="${1:?Falta la URL del repositorio Git}"
VERSION="${2:?Falta la rama o etiqueta a instalar}"
HOST="${3:?Falta la IP pública (o el dominio) con la que se entrará al sitio}"
APP_DIR=/opt/sgr/app
ENV_FILE=/etc/sgr/sgr.env

fijar() { sed -i "s|^$1=.*|$1=$2|" "$ENV_FILE"; }

if rpm -q mariadb105-server >/dev/null 2>&1; then
  echo "ERROR: está instalado mariadb105-server (MariaDB 10.5). Django 6.1 pide 10.11 o más: usa mariadb1011-server." >&2
  echo "       Pasos en docs/aws/DESPLIEGUE_AL2023.md, paso 1." >&2
  exit 1
fi
rpm -q mariadb1011-server >/dev/null 2>&1 || echo "Aviso: no hay mariadb1011-server en este equipo (¿la base está en otro servidor?). Debe ser MariaDB 10.11 o MySQL 8.4 como mínimo."

dnf install -y git gcc pkgconf-pkg-config python3.13 python3.13-devel mariadb1011-devel httpd mod_ssl || {
  echo "Si dnf dice «No match for argument», la imagen es antigua: sudo dnf upgrade --releasever=latest y vuelve a correr este script." >&2
  exit 1
}

id sgr >/dev/null 2>&1 || useradd --system --create-home --home-dir /opt/sgr --shell /usr/sbin/nologin sgr
mkdir -p /etc/sgr /var/www/acme/.well-known/acme-challenge
chown -R sgr:sgr /opt/sgr

if [ ! -d "$APP_DIR/.git" ]; then
  sudo -u sgr git clone "$REPO" "$APP_DIR"
fi
sudo -u sgr git -C "$APP_DIR" fetch --tags --prune
sudo -u sgr git -C "$APP_DIR" checkout "$VERSION"
sudo -u sgr git -C "$APP_DIR" pull --ff-only 2>/dev/null || true

sudo -u sgr python3.13 -m venv /opt/sgr/venv
sudo -u sgr /opt/sgr/venv/bin/pip install --upgrade pip
sudo -u sgr /opt/sgr/venv/bin/pip install -r "$APP_DIR/requirements.txt" -r "$APP_DIR/deploy/requirements-produccion.txt"
sudo -u sgr /opt/sgr/venv/bin/pip install mysqlclient

chmod 711 /opt/sgr
chmod 755 "$APP_DIR"

if [ ! -f "$ENV_FILE" ]; then
  cp "$APP_DIR/deploy/al2023/sgr.env.example" "$ENV_FILE"
  chown sgr:sgr "$ENV_FILE"
  chmod 600 "$ENV_FILE"
  fijar SECRET_KEY "$(python3.13 -c 'import secrets; print(secrets.token_urlsafe(64))')"
  fijar ALLOWED_HOSTS "$HOST"
  fijar CSRF_TRUSTED_ORIGINS "http://$HOST"
  if [ -t 0 ]; then
    read -r -s -p "Clave del usuario sgr_user de MariaDB (la que pusiste en phpMyAdmin): " CLAVE_BD; echo
    [[ "$CLAVE_BD" =~ ^[A-Za-z0-9_-]{8,}$ ]] || { echo "La clave debe tener 8 o más letras, números, - o _ (sin otros símbolos). Complétala a mano en $ENV_FILE." >&2; CLAVE_BD=""; }
    [ -z "$CLAVE_BD" ] || fijar DB_PASSWORD "$CLAVE_BD"
  else
    echo "Completa DB_PASSWORD en $ENV_FILE."
  fi
fi

bash "$APP_DIR/deploy/zonas_horarias.sh" || echo "Aviso: revisa las zonas horarias de MariaDB: sudo bash $APP_DIR/deploy/zonas_horarias.sh" >&2

cp "$APP_DIR/deploy/sgr.service" /etc/systemd/system/sgr.service
systemctl daemon-reload
systemctl enable sgr

sed "s|__HOST__|$HOST|g" "$APP_DIR/deploy/al2023/apache-http.conf" > /etc/httpd/conf.d/00-sgr.conf
# En una imagen de Amazon Linux 2023 limpia (sin la AMI LAMP), mod_ssl trae ssl.conf apuntando a un certificado de
# ejemplo que recién se genera al arrancar Apache por primera vez (servicio httpd-init); sin él, httpd -t falla.
# httpd-init solo actúa si falta el certificado o su llave, así que se puede repetir.
if [ -f /etc/httpd/conf.d/ssl.conf ] && { [ ! -s /etc/pki/tls/certs/localhost.crt ] || [ ! -s /etc/pki/tls/private/localhost.key ]; }; then
  systemctl start httpd-init.service
fi
httpd -t
systemctl enable --now httpd
systemctl reload httpd

cat <<MSG

Listo la primera parte. Siguen, en este orden:
  1) cd $APP_DIR && sudo bash deploy/actualizar.sh $VERSION        (migra, junta los estáticos y arranca el servicio)
  2) Solo si la base sgr_django está vacía (roles, tipos de gestión y tu superusuario):
       set -a; . $ENV_FILE; set +a; cd $APP_DIR
       sudo -E -u sgr /opt/sgr/venv/bin/python manage.py seed_roles
       sudo -E -u sgr /opt/sgr/venv/bin/python manage.py seed_management_types
       sudo -E -u sgr /opt/sgr/venv/bin/python manage.py createsuperuser
     Si la base ya tiene datos (se trabaja desde phpMyAdmin), salta este paso.
  3) HTTP ya funciona en http://$HOST/ ; para HTTPS:
       sudo bash deploy/al2023/https_certificado.sh $HOST tu-correo@ejemplo.cl
MSG
