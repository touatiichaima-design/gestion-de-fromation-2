# Plateforme de gestion des formations - PFE DevOps

[![CI/CD Pipeline](https://github.com/touatiichaima-design/gestion-de-fromation-2/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/touatiichaima-design/gestion-de-fromation-2/actions/workflows/ci-cd.yml)

Projet de fin d'études : **conception, conteneurisation et déploiement d'une plateforme de gestion des formations basée sur une architecture DevOps**.

La plateforme gère les formations, les formateurs, les participants, les inscriptions, les profils et les notifications.

## Stack technique

| Domaine | Outils |
|---|---|
| Application | Django 5.2 LTS (Python 3.12), PostgreSQL 15, Bootstrap |
| Conteneurisation | Docker, Docker Compose, Docker Hub |
| CI/CD | GitHub Actions (build, scan Trivy, publication) |
| Orchestration | Kubernetes (Minikube), Helm |
| Supervision | Prometheus, Grafana (kube-prometheus-stack) |
| Sécurité | Trivy, GitHub Code Scanning, secrets GitHub et Kubernetes |

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `base/`, `gestion_formation/`, `templates/`, `static/` | Application Django |
| `k8s/` | Manifestes Kubernetes (namespace, ConfigMap, PVC, PostgreSQL, web) |
| `monitoring/` | Valeurs Helm de Prometheus et Grafana |
| `terraform/` | Infrastructure as Code : cluster multi-nœuds (local), AKS (Azure) et déploiement de l'application |
| `scripts/` | Installation des outils, déploiement, monitoring, exposition |
| `.github/workflows/` | Pipeline CI/CD |
| `docs/scrum/` | Méthodologie Scrum et Product Backlog |

## Démarrage rapide

```bash
# Environnement local (Docker Compose)
docker compose up -d

# Cluster Kubernetes (Minikube)
./scripts/01-install-tools.sh
./scripts/02-deploy-app.sh
./scripts/03-monitoring.sh
```

## Gestion de projet : Scrum

Le projet est piloté en **Scrum**, en 6 sprints.
- Méthodologie (rôles, cérémonies, Definition of Done) : [docs/scrum/SCRUM.md](docs/scrum/SCRUM.md)
- Product Backlog : les [issues](https://github.com/touatiichaima-design/gestion-de-fromation-2/issues?q=is%3Aissue)
- Sprints : les [milestones](https://github.com/touatiichaima-design/gestion-de-fromation-2/milestones?state=all)
- Tableau Scrum : [GitHub Projects](https://github.com/users/touatiichaima-design/projects/1)

## Déploiement continu (GitOps avec Argo CD)

Le pipeline GitHub Actions ne se connecte jamais au cluster :

1. **CI** : tests Django, build de l'image, scan Trivy, push sur Docker Hub (`<image>:<sha du commit>`).
2. **CD** : le job `deploy-gitops` écrit ce tag dans `k8s/kustomization.yaml` et le commite (`[skip ci]`).
3. **Argo CD**, installé dans le cluster (`scripts/06-argocd.sh`), surveille le dossier `k8s/` de la branche `main`.
   Il détecte le nouveau tag et met à jour le Deployment `web` (rolling update, sans coupure).

Le cluster va lui-même chercher les changements dans Git (modèle *pull*) : il n'a pas besoin d'être joignable depuis Internet.
Interface : `https://<minikube ip>:30443` (utilisateur `admin`, mot de passe affiché par le script).

## Accès public (Cloudflare Tunnel)

La plateforme tourne sur un cluster local, mais elle est rendue accessible sur Internet, en HTTPS avec un certificat reconnu, grâce à **Cloudflare Tunnel** :

- `cloudflared` (service systemd `pfe-tunnel`) ouvre une connexion **sortante** vers Cloudflare : aucun port n'est ouvert sur la box ni sur la VM ;
- Cloudflare publie une adresse `https://<nom>.trycloudflare.com` et renvoie le trafic vers l'Ingress NGINX (NodePort HTTPS) ;
- l'origine `https://*.trycloudflare.com` est autorisée dans `CSRF_TRUSTED_ORIGINS` (`k8s/01-configmap.yaml`).

Installation : `bash scripts/07-tunnel.sh` (affiche l'adresse publique).
Adresse courante : `sudo journalctl -u pfe-tunnel | grep trycloudflare`.
L'adresse change à chaque redémarrage du service (tunnel rapide, sans compte).