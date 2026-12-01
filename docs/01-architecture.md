# 1. Plan and architecture

**Read this first.** It explains what you build, why it is built this way, and how the parts talk to each other. No commands here.
**Time:** about 15 minutes.

## 1.1 What you build

A small web app, the **GitOps Dashboard**, runs in a Kubernetes cluster on your own Windows PC. **Argo CD** deploys it from a GitHub repository. You never run `kubectl apply` on the app. You change a file, commit, push, and the cluster follows.

The dashboard shows what GitOps does: which version is live, which Pods answer, and what changed while the page was open. That makes each test in [guide 7](07-gitops-tests.md) something you can see, not only read in a log.

## 1.2 GitOps in one page

**GitOps** means Git holds the desired state of your system, and software keeps the real system equal to it. Everything is a change to Git: a new version, a setting, a rollback.

The OpenGitOps project ([opengitops.dev](https://opengitops.dev/)) names four principles. In short:

| Principle | What it means here |
|---|---|
| Declarative | You describe the result you want in YAML, not a list of commands to run. |
| Versioned and immutable | The description lives in Git, which keeps the full history. |
| Pulled automatically | A program reads the description from Git by itself. Nobody pushes it into the cluster. |
| Continuously reconciled | The program keeps comparing the real state with the description and corrects the difference. |

**Push and pull.** In classic CI/CD a pipeline *pushes* a release into the cluster. In GitOps an agent inside the cluster *pulls* the state from Git.

| | Push (classic pipeline) | Pull (GitOps with Argo CD) |
|---|---|---|
| Who changes the cluster | A pipeline or script from outside | An agent inside the cluster |
| Cluster credentials | The pipeline usually needs them | Nothing outside needs them. The agent only reads Git |
| A manual change in the cluster | Stays until the next deploy, often unnoticed | Seen as drift and undone (self-heal) |
| Rollback | Run an older pipeline | Revert a commit |
| Audit trail | Pipeline logs | Git history: who, what, when |

## 1.3 The picture

![Architecture diagram](architecture.png)

The numbers are the order of events:

| Step | What happens |
|---|---|
| 1 | You `git push` code and manifests to GitHub. |
| 2 | You `docker push` a new image version to Docker Hub. |
| 3 | Argo CD's repo-server pulls the repository, about every 3 minutes. |
| 4 | It turns the files into the desired state and hands it to the controller. |
| 5 | The controller applies the changes (automatic sync, with prune). |
| 6 | The controller keeps watching the live state and reverts drift (self-heal). |
| 7 | The kubelet pulls the image tag that the Deployment names. |
| 8 | You open the app through the Service (NodePort 30080). |
| 9 | You open the Argo CD page over HTTPS (tunnel on port 8443). |

There are two kinds of change, and the project shows both:

| Loop | You change | What runs | Pods restart? |
|---|---|---|---|
| Release | The image tag in `k8s/deployment.yaml` (after pushing a new image) | A rolling update | Yes, one by one |
| Configuration | A value in `k8s/configmap.yaml` | Kubernetes refreshes the mounted files | No |

## 1.4 The parts

| Part | Role in this project | Runs where | Cost |
|---|---|---|---|
| Git | Version control | Your PC | Free |
| GitHub | Hosts the repository, the source of truth | Cloud | Free for a public repository |
| Docker Desktop | Builds and runs images | Your PC | Free for personal and education use |
| Docker Hub | Stores the images, one tag per version | Cloud | Free for a public repository |
| Kubernetes (Minikube) | The cluster | Your PC, inside Docker | Free |
| kubectl | The command line for the cluster | Your PC | Free |
| Argo CD v3.6.1 | The GitOps controller | In the cluster, namespace `argocd` | Free, open source |
| Flask and gunicorn | The demo app and its web server | In the Pods | Free, open source |
| PowerShell scripts | Small helpers: configure, build, open Argo CD | Your PC | Part of this project |

## 1.5 Names used everywhere

| Thing | Name |
|---|---|
| GitHub repository | `gitops-argocd-k8s` (public, branch `main`) |
| Docker Hub repository | `YOUR_DOCKERHUB_USERNAME/gitops-dashboard` |
| Image tags | `1.0.0`, then `1.1.0` |
| Namespaces | `argocd` for Argo CD, `gitops-demo` for the app |
| Argo CD Application | `gitops-dashboard`, in the namespace `argocd` |
| Deployment and Service | `gitops-dashboard` (the container is called `dashboard`) |
| ConfigMap | `gitops-dashboard-config` |
| Ports | 8080 in the container, 80 on the Service, 30080 NodePort, 8443 for the Argo CD tunnel |
| ConfigMap mount | `/etc/gitops-config` |
| User ID in the container | 10001 |

## 1.6 The repository

```
gitops-argocd-k8s/
├── README.md                  front page of the repository
├── Dockerfile                 recipe for the image
├── .dockerignore              files Docker must not send to the build
├── .gitignore                 files Git must not track
├── .gitattributes             line-ending rules
├── LICENSE                    MIT license
├── argocd/
│   └── application.yaml       tells Argo CD what to watch and where to deploy
├── k8s/
│   ├── namespace.yaml         the namespace gitops-demo
│   ├── configmap.yaml         banner, theme and environment label
│   ├── deployment.yaml        two Pods running the image
│   └── service.yaml           NodePort Service
├── src/
│   ├── backend/               Flask app, gunicorn settings, tests
│   └── frontend/              the web page: index.html, css, js, fonts
├── scripts/
│   ├── configure.ps1          puts your user names into the files
│   ├── build-and-push.ps1     builds and pushes the image
│   └── argocd-ui.ps1          opens the Argo CD page
├── docs/                      these guides and the diagram
├── extras/
│   ├── interview-prep.md      50 questions and answers, short explanations
│   ├── project-report.pdf     the report, 2 pages
│   └── project-report.html    editable source of the report
└── screenshots/               your screenshots from the tests
```

Argo CD watches **only `k8s/`**. The Application file lives in `argocd/`, outside that folder, so Argo CD does not try to manage its own Application.

## 1.7 Design decisions

| Decision | Why | What you give up |
|---|---|---|
| Minikube with the Docker driver | Free, one command, real Kubernetes | One node only, so no demo of high availability |
| Plain YAML, no Helm or Kustomize | You see every field, and there is no template language to learn | No per-environment variants |
| A public repository | Argo CD reads it without any credential | Nothing secret may be in it. Nothing is. |
| Application file outside `k8s/` | No loop where Argo CD manages itself | You apply the Application by hand once |
| The image is built by a script | No extra account or pipeline | One manual step per release (see future work) |
| A release is a tag change in Git | Every release is a commit you can review and revert | You edit a file instead of clicking a button |
| NodePort and `minikube service --url` | No ingress controller to install | On Windows the tunnel window must stay open |
| Argo CD polls Git (about 3 minutes) | Minikube on your PC has no public address for a webhook | A short delay (a hard refresh skips it) |
| Two replicas, `maxUnavailable: 0` | You can watch a rolling update with no downtime | Uses more memory |
| The app reads ConfigMap files on every request | A config change shows without a restart | A little extra file reading |

## 1.8 Security in this project

| Measure | Where |
|---|---|
| The container runs as a normal user (10001), not root | `Dockerfile`, `runAsNonRoot` in the Deployment |
| The root file system is read-only | `readOnlyRootFilesystem: true` |
| All Linux capabilities dropped, no privilege escalation, default seccomp | Container and Pod `securityContext` |
| The namespace enforces the `restricted` Pod Security level | `k8s/namespace.yaml` |
| No Kubernetes API token inside the Pods | `automountServiceAccountToken: false` |
| Fixed version tags, never `:latest` | Deployment and build script |
| No secrets in Git, scans before every push | `.gitignore`, [guide 4](04-github.md) |
| The Argo CD first-login secret is deleted after you change the password | [guide 6](06-argocd.md) |
| The web page sends restrictive headers and writes server text only as plain text | `src/backend/app.py`, `src/frontend/js/app.js` |

## 1.9 Out of scope

These are real GitOps topics that this project leaves out on purpose, to stay small enough to understand: webhooks, ingress and TLS, several environments (dev, staging, production), Helm and Kustomize, a CI pipeline that builds the image, secret management (for example Sealed Secrets), single sign-on and RBAC, monitoring, and progressive delivery (canary, blue-green). They are listed again as future enhancements in the interview material.

Next: [2. Install the tools on Windows](02-windows-setup.md).
