# GitOps Workflow Using Argo CD on Kubernetes

A small web app, the **GitOps Dashboard**, runs on a local Kubernetes cluster (Minikube). **Argo CD** deploys it from this repository. You change a file, commit, push, and the cluster follows. A change made by hand in the cluster is undone.

![Architecture](docs/architecture.png)

## What this project shows

- **Git is the source of truth.** Argo CD pulls the desired state from GitHub and applies it.
- **Automatic sync, pruning and self-healing.** Edits in Git reach the cluster. Manual edits in the cluster are reverted.
- **Configuration without a restart.** The banner and theme come from a ConfigMap, so a commit changes the page and no Pod restarts.
- **Releases and rollbacks as commits.** A new version is a changed image tag. A rollback is `git revert`.
- **A hardened Pod.** Non-root user, read-only file system, no capabilities, and a namespace that enforces the `restricted` Pod Security level.

## Tools

| Tool | Version or note |
|---|---|
| Kubernetes | Minikube, Docker driver |
| Argo CD | v3.6.1 |
| Docker and Docker Hub | Image built from `python:3.13-slim` |
| App | Flask 3.1.3, gunicorn 27.0.1 |
| Git and GitHub | Public repository, branch `main` |
| kubectl, YAML, PowerShell | Windows 10 or 11 |

All of them are free.

## How it flows

1. You `git push` code and manifests to GitHub.
2. You `docker push` an image version to Docker Hub.
3. Argo CD pulls the repository (about every 3 minutes).
4. It renders the files into the desired state.
5. The controller applies the difference (auto-sync, prune).
6. The controller watches the live state and reverts drift (self-heal).
7. The kubelet pulls the image tag named in the Deployment.
8. You open the app through the Service (NodePort 30080).
9. You open the Argo CD page over HTTPS (tunnel on port 8443).

## Repository layout

| Path | Content |
|---|---|
| `src/backend`, `src/frontend` | The Flask app and its web page |
| `Dockerfile`, `.dockerignore` | The image recipe |
| `k8s/` | The manifests Argo CD deploys: namespace, ConfigMap, Deployment, Service |
| `argocd/application.yaml` | The Argo CD Application: what to watch, where to deploy, sync policy |
| `scripts/` | PowerShell helpers: `configure.ps1`, `build-and-push.ps1`, `argocd-ui.ps1` |
| `docs/` | Step-by-step guides |
| `screenshots/` | Where your screenshots from the tests go |
| `extras/` | Interview preparation (`interview-prep.md`) and the 2-page project report (`project-report.pdf`, with its editable source `project-report.html`) |

## Quick start

Follow the guides in this order. Each one names its terminal and folder and ends with a check.

1. [Plan and architecture](docs/01-architecture.md) (read first)
2. [Install the tools on Windows](docs/02-windows-setup.md)
3. [The app and the Docker image](docs/03-app-and-docker.md)
4. [GitHub, and the first image push](docs/04-github.md)
5. [The Kubernetes manifests](docs/05-kubernetes.md)
6. [Install and configure Argo CD](docs/06-argocd.md)
7. [The four GitOps tests](docs/07-gitops-tests.md)
8. [Testing and troubleshooting](docs/08-testing-and-troubleshooting.md) (use whenever something fails)

After the tests, use the material in `extras/`: [interview preparation](extras/interview-prep.md) (50 questions with answers, short explanations, limits and next steps) and the [project report](extras/project-report.pdf) (2 pages).

Before you build, set your own Docker Hub and GitHub user names in the files:

```powershell
.\scripts\configure.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -GitHubUser YOUR_GITHUB_USERNAME
```

## The tests

| Test | You do | You see |
|---|---|---|
| 1. Initial deployment | Apply one Application file | Argo CD creates the namespace, ConfigMap, Deployment and Service by itself |
| 2A. Configuration change | Edit `k8s/configmap.yaml`, commit, push | New banner and theme, no Pod restart |
| 2B. New version | Build and push `1.1.0`, change the image tag, commit, push | A rolling update from `1.0.0` to `1.1.0` |
| 3. Self-healing | Scale, delete a Service or a Pod by hand | Argo CD or Kubernetes puts it back |
| 4. Version management | `git revert` the release commit | The cluster returns to `1.0.0` |

## License

MIT. See [LICENSE](LICENSE).
