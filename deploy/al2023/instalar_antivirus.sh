#!/usr/bin/env bash
# Instala ClamAV (clamd) y lo conecta con el SGR (v56). Se corre una vez, como root:
#     sudo bash deploy/al2023/instalar_antivirus.sh
# clamd carga la base de firmas en memoria: necesita alrededor de 1,5 GB de RAM libres. En una instancia de 1 GB
# hay que agregar swap o usar una instancia más grande antes de activarlo.
set -euo pipefail

MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$MEM_MB" -lt 1800 ]; then
  echo "Aviso: la instancia tiene ${MEM_MB} MB de RAM; clamd puede quedarse sin memoria. Agrega swap o usa una instancia mayor." >&2
fi

if ! dnf install -y clamav clamd clamav-update; then
  echo "No se pudieron instalar los paquetes de ClamAV desde los repositorios de esta instancia." >&2
  echo "Revisa 'dnf search clamav'; el SGR sigue funcionando sin antivirus mientras SGR_ANTIVIRUS esté vacío." >&2
  exit 1
fi

CONF=/etc/clamd.d/scan.conf
sed -i 's/^Example/#Example/' "$CONF" /etc/freshclam.conf
grep -q '^LocalSocket ' "$CONF" || echo 'LocalSocket /run/clamd.scan/clamd.sock' >> "$CONF"
grep -q '^LocalSocketGroup ' "$CONF" || echo 'LocalSocketGroup virusgroup' >> "$CONF"
grep -q '^LocalSocketMode ' "$CONF" || echo 'LocalSocketMode 660' >> "$CONF"
grep -q '^StreamMaxLength ' "$CONF" || echo 'StreamMaxLength 25M' >> "$CONF"

# El servicio del SGR corre como el usuario sgr: entra al grupo que puede usar el socket de clamd.
getent group virusgroup >/dev/null || groupadd -r virusgroup
usermod -a -G virusgroup sgr

freshclam || echo "Aviso: freshclam no pudo bajar las firmas ahora; el servicio clamav-freshclam lo reintentará." >&2
systemctl enable --now clamav-freshclam || true
systemctl enable --now clamd@scan

for _ in $(seq 1 60); do
  [ -S /run/clamd.scan/clamd.sock ] && break
  sleep 2
done
[ -S /run/clamd.scan/clamd.sock ] || { echo "clamd no creó su socket; revisa 'journalctl -u clamd@scan'." >&2; exit 1; }

if ! grep -q '^SGR_ANTIVIRUS=' /etc/sgr/sgr.env; then
  printf '\n# Antivirus (v56)\nSGR_ANTIVIRUS=clamd\nSGR_ANTIVIRUS_SOCKET=/run/clamd.scan/clamd.sock\n' >> /etc/sgr/sgr.env
fi
systemctl restart sgr
echo "Listo: los archivos subidos se revisan con ClamAV."
