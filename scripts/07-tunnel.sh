#!/usr/bin/env bash
# Accès public à la plateforme via Cloudflare Tunnel (sans ouvrir de port sur la box ni sur la VM).
# Le programme cloudflared ouvre une connexion SORTANTE vers Cloudflare, qui publie une adresse
# https://<nom-aleatoire>.trycloudflare.com avec un certificat reconnu, et renvoie le trafic
# vers l'Ingress NGINX du cluster (NodePort HTTPS 30349).
set -euo pipefail

NODE_IP=$(minikube ip)
HTTPS_PORT=$(kubectl -n ingress-nginx get svc ingress-nginx-controller \
  -o jsonpath='{.spec.ports[?(@.name=="https")].nodePort}')

# 1) Installer cloudflared (binaire officiel publié par Cloudflare sur GitHub)
if ! command -v cloudflared >/dev/null; then
  curl -fsSL -o /tmp/cloudflared \
    https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
  sudo install -m 755 /tmp/cloudflared /usr/local/bin/cloudflared && rm -f /tmp/cloudflared
fi

# 2) Service systemd : le tunnel démarre avec la VM et redémarre en cas d'erreur
sudo tee /etc/systemd/system/pfe-tunnel.service >/dev/null <<EOF
[Unit]
Description=PFE - accès public par Cloudflare Tunnel vers l'Ingress NGINX
After=network-online.target docker.service
Wants=network-online.target

[Service]
User=$USER
ExecStart=/usr/local/bin/cloudflared tunnel --no-autoupdate \\
  --url https://${NODE_IP}:${HTTPS_PORT} \\
  --no-tls-verify \\
  --http-host-header formation.pfe.local \\
  --origin-server-name formation.pfe.local
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now pfe-tunnel.service
sudo systemctl restart pfe-tunnel.service

# 3) Afficher l'adresse publique attribuée
for i in $(seq 1 30); do
  URL=$(sudo journalctl -u pfe-tunnel --since "-2min" --no-pager 2>/dev/null \
        | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1 || true)
  [ -n "${URL}" ] && break
  sleep 2
done
echo "Adresse publique : ${URL:-introuvable (voir journalctl -u pfe-tunnel)}"
