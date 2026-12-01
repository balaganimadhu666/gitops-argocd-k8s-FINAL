# 3. The application and the Docker image

**Terminal:** Windows PowerShell. **Folder:** the project folder, `C:\Users\YOUR_NAME\projects\gitops-argocd-k8s` (section 3.1 creates it).
**Time:** about 45 minutes.
**What this guide covers:** the app, the Dockerfile, image tags, the Docker Hub repository, and building and testing the image on your PC. The **push** to Docker Hub is step 4.8 of [guide 4](04-github.md), because the image records the Git commit it was built from and that commit does not exist yet.

## 3.1 Put the project on your PC

Unzip the project into a folder called `projects` in your user folder. In PowerShell:

```powershell
New-Item -ItemType Directory -Force "$HOME\projects" | Out-Null
Expand-Archive -Path "$HOME\Downloads\gitops-argocd-k8s-PART-2.zip" -DestinationPath "$HOME\projects"
cd "$HOME\projects\gitops-argocd-k8s"
dir
```

If the zip is somewhere else, change the path in the second line. You can also right-click the zip, choose **Extract All**, and pick `C:\Users\YOUR_NAME\projects`. The zip holds a note called `PART-2-INDEX.md` next to the project folder. The **project folder** is the one that contains `Dockerfile`. `dir` must list `Dockerfile`, `README.md`, `argocd`, `docs`, `k8s`, `scripts` and `src`.

Every guide from here on starts in this folder.

## 3.2 What the app is

The GitOps Dashboard is a small web app written with Flask (a Python web library). It exists to make a GitOps change visible. It shows which version is running, which pods answer your requests, and what changed while the tab was open.

| Part of the page | Shows | Comes from |
|---|---|---|
| Banner, colour, environment label | A message, one of 5 colour themes, a short label | The ConfigMap `k8s/configmap.yaml` |
| Big version number | The release that runs | The image tag in `k8s/deployment.yaml` |
| Pods answering requests | Every pod that replied recently, so you see load sharing and rollouts | The page asks `/api/info` every few seconds |
| What changed while this tab was open | A log: new pod, pod stopped, release complete, theme changed | The page compares the answers over time |
| This release | Version, Git commit, build date, namespace, Python version | Image build arguments and the Downward API |
| Health checks | The state of `/healthz` and `/readyz` | The same addresses Kubernetes calls |

Add `?poll=1` to the address to ask once per second instead of every 3 seconds. The allowed range is 0.25 to 30 seconds.

### Routes

| Address | Answer | Used by |
|---|---|---|
| `/` | The web page | You |
| `/css/...`, `/js/...`, `/fonts/...`, `/favicon.svg` | Static files | The page |
| `/healthz` | JSON with `status: ok` and the pod name. It only says that the process answers. | Kubernetes liveness probe |
| `/readyz` | JSON with `status`: `ready` and HTTP 200, or `not ready` and HTTP 503. It checks that the page file can be read and reports where the config came from. | Kubernetes readiness probe |
| `/api/info` | One JSON snapshot: `app`, `version`, `build` (commit, date), `pod` (name, ip, node, namespace), `runtime`, `requests_served`, `config`, `server_time` | The page |
| `/api/config` | Only the ConfigMap values: `environment`, `banner_message`, `theme`, a short `revision` code and the `source` (`configmap` or `defaults`) | Scripts |
| `/metrics` | Counters in the Prometheus text format | Monitoring tools |

Every answer names the pod that sent it. That is how the page can show a rolling update.

### Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | The port the app listens on |
| `CONFIG_DIR` | `/etc/gitops-config` | The folder with the ConfigMap files `environment`, `banner_message`, `theme` |
| `APP_VERSION` | `0.0.0-dev` | The version to show. The image build sets it. |
| `BUILD_COMMIT`, `BUILD_DATE` | `unknown` | Set by the image build |
| `POD_NAME` | The computer's host name | Kubernetes fills it in (the Downward API) |
| `POD_NAMESPACE` | `not-in-kubernetes` | Kubernetes fills it in |
| `POD_IP`, `NODE_NAME` | `unknown` | Kubernetes fills them in |
| `FRONTEND_DIR` | The `frontend` folder next to the `backend` folder | Where the page files are |
| `GUNICORN_THREADS` | `4` | Threads of the production server |
| `LOG_LEVEL` | `info` | Log detail of the production server |

Text from the ConfigMap is cut to safe lengths (40 characters for the label, 200 for the banner), and a theme that is not in the list falls back to `indigo`. The page writes server text only with `textContent`, so it cannot run script from it.

## 3.3 Run the app on your PC without Docker

You need Python 3.10 or newer ([guide 2](02-windows-setup.md)).

```powershell
cd $HOME\projects\gitops-argocd-k8s\src\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

The test run should end with `20 passed`. Then start the app:

```powershell
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:8080. The banner says `No ConfigMap found`, because there is no ConfigMap outside Kubernetes. That is correct. Press **Ctrl+C** to stop. This runs Flask's built-in development server. The container uses gunicorn instead.

| Command part | Meaning |
|---|---|
| `python -m venv .venv` | Makes a private folder for this project's Python packages. |
| `.\.venv\Scripts\python.exe` | Uses that private Python directly. It avoids the PowerShell "scripts are disabled" error that appears when you activate the environment. |
| `-r requirements-dev.txt` | Installs the pinned packages for the app and for the tests. |

The `.venv` folder is listed in `.gitignore` and `.dockerignore`, so it is never pushed to GitHub or sent to the image build.

Go back to the project folder before the next steps:

```powershell
cd $HOME\projects\gitops-argocd-k8s
```

## 3.4 The Dockerfile, line by line

A Dockerfile is the recipe for an image. Read it with the file open: [Dockerfile](../Dockerfile). It has two stages. The first installs the Python packages. The second copies only the result, so build tools stay behind. The final image is smaller and has less to attack.

### Stage 1: the builder

| Line | What it does |
|---|---|
| `FROM python:3.13-slim AS builder` | Start from the official Python 3.13 image in its `slim` form. Name this stage `builder`. |
| `ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1` | Stop pip from keeping a download cache and from checking for a new pip. Both save space and time. |
| `RUN python -m venv /opt/venv` | Create a virtual environment in `/opt/venv`. Everything pip installs goes there, so one folder can be copied to the next stage. |
| `ENV PATH="/opt/venv/bin:$PATH"` | Put that environment first on the search path, so `pip` and `python` mean the ones inside it. |
| `WORKDIR /build` | Work in `/build` from now on. |
| `COPY src/backend/requirements.txt .` | Copy only the list of packages. Docker keeps the result of each step. Packages are downloaded again only when this file changes, not on every code edit. |
| `RUN pip install -r requirements.txt` | Install the exact pinned versions. |

### Stage 2: the image that runs

| Line | What it does |
|---|---|
| `FROM python:3.13-slim AS runtime` | Start again from a clean image. Nothing from stage 1 comes along unless it is copied. |
| `ARG APP_VERSION=0.0.0-dev` | A value you can pass at build time with `--build-arg`. This is the release number. |
| `ARG BUILD_COMMIT=unknown` | The Git commit the image was built from. |
| `ARG BUILD_DATE=unknown` | The build date. |
| `LABEL org.opencontainers.image.title="gitops-dashboard"` | Labels are notes stored in the image. These use the standard OCI names: title, description, version, revision, created and source. |
| `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1` | Do not write `.pyc` files (the file system is read-only in Kubernetes), and print log lines at once. |
| `PATH="/opt/venv/bin:$PATH"` | Use the copied environment. |
| `APP_VERSION=${APP_VERSION}` | Turn the build argument into an environment variable, so the running app can read it and show it. `BUILD_COMMIT` and `BUILD_DATE` are handled the same way. |
| `PORT=8080` | The port the app listens on. |
| `CONFIG_DIR=/etc/gitops-config` | The folder where Kubernetes mounts the ConfigMap. |
| `RUN groupadd --system --gid 10001 app` | Create a group named `app` with the number 10001. |
| `useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app` | Create a user `app` with the number 10001, no home folder and no login shell. |
| `COPY --from=builder /opt/venv /opt/venv` | Copy the finished environment from stage 1. |
| `WORKDIR /app/backend` | The app's working folder. |
| `COPY src/backend/app.py src/backend/config.py src/backend/gunicorn.conf.py ./` | Copy only the three files the server needs. Tests are left out. |
| `COPY src/frontend /app/frontend` | Copy the web page files. The app finds them in the folder next to `backend`. |
| `USER 10001:10001` | From here on, and when the container runs, act as that user, never as root. The user is given as a number because Kubernetes can only check "run as non-root" against a number. |
| `EXPOSE 8080` | Documentation only. It tells readers which port the app uses. A port is published by `docker run -p` or by a Kubernetes Service. |
| `HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3` | Docker runs the check below every 30 seconds. A check that takes longer than 3 seconds fails. Failures in the first 5 seconds do not count. Three failures in a row make the container `unhealthy`. `docker ps` shows the result. **Kubernetes ignores this line** and uses the probes in `k8s/deployment.yaml`. |
| `CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '8080'), timeout=2)"]` | The check itself: a one-line Python program that requests `/healthz` on the app's own port. It succeeds when the app answers. Python is used because the slim image has no `curl`. |
| `CMD ["gunicorn", "--config", "gunicorn.conf.py", "app:create_app()"]` | The command that starts the app. Gunicorn is a production web server. `app:create_app()` means "call the function `create_app` in `app.py`". The square-bracket form starts the program directly, so it receives the stop signal from Kubernetes. |

### The `.dockerignore` file

Docker sends the project folder to the builder. [.dockerignore](../.dockerignore) lists what must stay out: `.git`, the docs, the Kubernetes files, the scripts, the tests, caches and virtual environments, and anything that looks like a secret (`.env`, `*.pem`, `*.key`). A small context builds faster, and a file that is not sent cannot end up in the image.

## 3.5 Image tags and versions

| Rule | Why |
|---|---|
| Use `MAJOR.MINOR.PATCH`, for example `1.0.0` and `1.1.0` | Everyone can see which release is newer. |
| Never use `:latest` | `latest` moves. Two pods could run different code under the same tag, and you could not roll back to "what it was before". |
| Never overwrite a tag that you pushed | A tag then always means one exact image, so a rollback finds exactly what ran before. |
| One tag per release, one commit per image | The image stores its Git commit. The dashboard shows it under "This release". |

## 3.6 Docker Hub: account, repository, login

You do this now and use it in step 4.8.

1. Create a free account at https://hub.docker.com/. Your **Docker ID** has 4 to 30 letters and digits. Docker stores it in lowercase.
2. Create the repository by hand, so you control its visibility. Sign in and choose **My Hub, Repositories, Create repository**. Pick your own account as the namespace. Name it exactly `gitops-dashboard`. Choose **Public**, which means everyone can pull it. This matters: Kubernetes in Minikube pulls the image without a password. Docker's guide: https://docs.docker.com/docker-hub/repos/create/
3. Sign in on your PC. Either sign in to Docker Desktop with your account, or run:

   ```powershell
   docker login
   ```

   Type your Docker ID and password at the prompt. If you use two-factor sign-in, create a personal access token and use it as the password: https://docs.docker.com/security/access-tokens/personal-access-tokens/ . Type it only at the prompt. **Never put a password or token in a file of this project.**

## 3.7 Build the image and test it on your PC

Docker Desktop must be running. In the project folder:

```powershell
.\scripts\build-and-push.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -Version 1.0.0
```

If Windows blocks the script, run it with `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build-and-push.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -Version 1.0.0`.

Without `-Push` the script only builds. You should see `Building YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0`, the build log, an image table that lists the tag `1.0.0`, and `Built locally only`. The first build downloads the Python image and the packages, so allow a few minutes. The commit shows as `unknown`, because the project has no Git commit yet. That is fine for this test.

Run the image:

```powershell
docker run --rm -p 8080:8080 YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0
```

Open http://127.0.0.1:8080. The page shows version `1.0.0`. Stop it with **Ctrl+C**. While it runs, open a second PowerShell window for these checks:

| Check | Command | You should see |
|---|---|---|
| Health | `docker ps` | The container with `(health: starting)` first and `(healthy)` after about half a minute |
| Not root | `docker run --rm YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0 id` | `uid=10001(app) gid=10001(app)` |
| Read-only disk | `docker run --rm --read-only --tmpfs /tmp -p 8080:8080 YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0` | The page loads. Kubernetes uses the same settings. Stop the first container before you start this one. |

When you are happy, go on to [guide 4](04-github.md). It puts your names into the files, makes the first commit, pushes the code to GitHub, and then builds and pushes the release image.

## 3.8 If something fails

| What you see | Cause | Fix |
|---|---|---|
| `error during connect` or `cannot connect to the Docker daemon` | Docker Desktop is not running | Start it and wait for the engine. |
| `pip` cannot download packages during the build | No internet, or a VPN or proxy blocks it | Turn the VPN off and build again. |
| `port is already allocated` from `docker run` | Another program or an older container uses port 8080 | Stop it, or publish another port: `-p 8081:8080`, and open http://127.0.0.1:8081. |
| `python` is not found, or opens the Microsoft Store | The Python alias or PATH is wrong | See [guide 2](02-windows-setup.md), section 2.4. |
| `pytest` says it cannot import `app` | You ran it from the wrong folder | Run it inside `src\backend`. |
| The script is blocked | Windows blocks scripts by default | Use the `powershell -NoProfile -ExecutionPolicy Bypass -File` form shown above. |

More in [8. Testing and troubleshooting](08-testing-and-troubleshooting.md).

Next: [4. GitHub, and the first image push](04-github.md).
