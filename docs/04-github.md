# 4. GitHub, and the first image push

**Terminal:** Windows PowerShell. **Folder:** the project folder (`cd $HOME\projects\gitops-argocd-k8s`).
**Time:** about 30 minutes.
**Needs:** Git ([guide 2](02-windows-setup.md)), a free GitHub account (https://github.com/signup), and the Docker Hub account, public repository and login from [guide 3](03-app-and-docker.md), section 3.6.

## 4.1 How the pieces fit

| Place | Holds | Who reads it |
|---|---|---|
| Your PC | The working folder where you edit files | You |
| GitHub | The source of truth: code, `k8s/` manifests and the `argocd/` Application | Argo CD (it pulls), and you |
| Docker Hub | Images, one tag per version | The Minikube node, when it starts a Pod |

Argo CD reads **only GitHub**. A commit that exists only on your PC changes nothing in the cluster until you push it. This is the heart of GitOps: the cluster follows what is in Git.

## 4.2 Create the empty repository on GitHub

1. Sign in to GitHub and open https://github.com/new.
2. **Repository name:** `gitops-argocd-k8s` (exactly this name, because the files already use it).
3. Choose **Public**. Argo CD then reads it without a password ([guide 6](06-argocd.md), section 6.8).
4. Leave **Add a README file**, **Add .gitignore** and **Choose a license** all **off**. The project already has all three. If GitHub creates them too, your first push is rejected because the two histories differ.
5. Choose **Create repository**. Ignore the commands GitHub shows next. This guide has the ones you need.

## 4.3 Tell Git who you are

Every commit records a name and an email address. Use your own:

```powershell
git config --global user.name "YOUR NAME"
git config --global user.email "YOUR_EMAIL_ADDRESS"
```

Check:

```powershell
git config --global user.name
git config --global user.email
```

A public repository shows the commit email to everyone. If you prefer not to show your real address, GitHub can give you a private one: open **Settings, Emails** on GitHub and tick **Keep my email addresses private**. The page then shows an address that ends in `@users.noreply.github.com`. Use that address in the command above. GitHub's own guide: https://docs.github.com/en/get-started/git-basics/set-up-git

## 4.4 Put your names into the files

Three files contain an example name. This script replaces it with yours. It changes nothing else:

```powershell
.\scripts\configure.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -GitHubUser YOUR_GITHUB_USERNAME
```

If Windows blocks the script ([guide 2](02-windows-setup.md), section 2.12), run it this way:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\configure.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -GitHubUser YOUR_GITHUB_USERNAME
```

| File | What the script sets |
|---|---|
| `k8s/deployment.yaml` | The image Kubernetes pulls: `YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0` |
| `argocd/application.yaml` | The repository Argo CD watches: `https://github.com/YOUR_GITHUB_USERNAME/gitops-argocd-k8s.git` |
| `Dockerfile` | The `image.source` label that points back to your repository |

Your Docker Hub name must be lowercase. The script refuses anything else and tells you. You can run it again if you typed a name wrong. Check the result:

```powershell
Select-String -Path k8s\deployment.yaml,argocd\application.yaml -Pattern "image:","repoURL:"
```

Both lines must show **your** names, not `YOUR_...`.

## 4.5 Make the first commit

```powershell
git init -b main
git add .
git status
```

| Command | Meaning |
|---|---|
| `git init -b main` | Turns this folder into a Git repository. The first branch is called `main`, the branch Argo CD follows. |
| `git add .` | Marks every file for the next commit. Files that `.gitignore` lists are skipped. |
| `git status` | Shows what the commit will contain. |

Read the `git status` list. It must show the folders `argocd`, `docs`, `k8s`, `scripts` and `src`, and the files `Dockerfile`, `LICENSE` and so on. It must **not** show `.venv`, `__pycache__` or any `.env` file. Windows may print lines such as `warning: in the working copy of ..., LF will be replaced by CRLF`. They are harmless. Git stores the files with Unix line endings, which is what `.gitattributes` asks for.

Commit:

```powershell
git commit -m "Add GitOps Dashboard, Kubernetes manifests and Argo CD Application"
git log --oneline
```

`git log --oneline` shows one line: a short commit ID, then your message. That short ID is the commit the image will record.

## 4.6 Check before you push

Everything you push to a public repository is public for good. Two quick scans:

```powershell
git ls-files | Select-String -Pattern "\.env|\.pem|\.key|kubeconfig|\.venv|__pycache__"
git grep -n -E "dckr_pat_[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY"
```

| Scan | What it looks for | You should see |
|---|---|---|
| First | Tracked files with names that usually hold secrets or local clutter | **Nothing** |
| Second | Text shaped like a Docker Hub token, a GitHub token, an AWS key or a private key | **Nothing** |

A broader search for the words themselves shows what mentions them:

```powershell
git grep -l -i -E "password|token|secret"
```

Expected files: `.dockerignore`, `.gitignore`, `README.md`, the files in `docs`, `k8s/deployment.yaml` (a comment about an API token), `scripts/argocd-ui.ps1` (it reads a password from the cluster, it does not contain one) and `src/frontend/css/style.css` (design "tokens"). If another file appears, open it and look.

## 4.7 Push the code

```powershell
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/gitops-argocd-k8s.git
git push -u origin main
```

| Command | Meaning |
|---|---|
| `git remote add origin ADDRESS` | Gives the GitHub repository the short name `origin`. |
| `git push -u origin main` | Uploads branch `main`. `-u` remembers the link, so later you type only `git push`. |

The first push opens a window from **Git Credential Manager**, which comes with Git for Windows. Choose the browser sign-in, approve it on GitHub, and return to the terminal. Git stores the sign-in in Windows' credential store, so **no password or token is ever written into a file of this project**. GitHub does not accept your account password for Git over HTTPS. If no window appears, read GitHub's guide: https://docs.github.com/en/get-started/git-basics/caching-your-github-credentials-in-git

You should see lines such as `Writing objects: 100%`, then `* [new branch]      main -> main` and `branch 'main' set up to track 'origin/main'`.

**Check.** Open `https://github.com/YOUR_GITHUB_USERNAME/gitops-argocd-k8s` in a **private browser window**. You must see the folders `argocd`, `docs`, `k8s`, `scripts`, `src` and the README. If you see them without being signed in, Argo CD can read the repository too.

GitHub's guides for these steps: [adding locally hosted code](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github) and [pushing commits](https://docs.github.com/en/get-started/using-git/pushing-commits-to-a-remote-repository).

## 4.8 Build the image and push it to Docker Hub

The image records the Git commit it was built from, so you build it now, after the commit exists. Docker Desktop must be running and you must be signed in to Docker ([guide 3](03-app-and-docker.md), section 3.6).

```powershell
git status
```

It must say `nothing to commit, working tree clean`. If it lists changes, commit them first. Then:

```powershell
.\scripts\build-and-push.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -Version 1.0.0 -Push
```

The script reads the short commit ID, builds the image with the version, commit and date as build arguments, tags it `YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0`, and pushes it. It is fine that you already built `1.0.0` on your PC in guide 3. This build replaces that local copy.

You should see the build log, a table that lists tag `1.0.0`, then `Pushing ...` with lines that end in `Pushed` (or `Layer already exists`), a line that starts with `1.0.0: digest: sha256:`, and finally `Pushed. Tags are listed at https://hub.docker.com/r/...`.

**Check.** Open `https://hub.docker.com/r/YOUR_DOCKERHUB_USERNAME/gitops-dashboard/tags` in a **private browser window**. Tag `1.0.0` must be listed. If you see it without signing in, Minikube can pull it too.

**One rule from now on:** a version tag is pushed **once**. If you must change the code after pushing `1.0.0`, build `1.0.1` or `1.1.0`. Never overwrite a tag ([guide 3](03-app-and-docker.md), section 3.5).

## 4.9 Your everyday Git routine

Every change in this project follows the same four commands:

```powershell
git status
git add PATH_OF_THE_FILE
git commit -m "Short message in the imperative"
git push
```

| Habit | Why |
|---|---|
| Add files by name while you test | You see exactly what goes into each commit. |
| One change per commit | History in Argo CD and `git log` stays readable, and a revert undoes one thing. |
| Write the message as an order: `Change the dashboard theme to emerald`, `Deploy 1.1.0` | A reader of the history knows what happened. |
| Run `git log --oneline` | It shows the history, the same list that Argo CD shows under **History and Rollback**. |

**If `git push` says `rejected` and `fetch first`**, GitHub has a commit you do not have, for example a file you edited on the website. Bring it in, then push again:

```powershell
git pull --rebase origin main
git push
```

## 4.10 What never goes into Git

| Never commit | Why | Where it belongs |
|---|---|---|
| Passwords and access tokens (GitHub, Docker Hub, Argo CD) | Anyone can read a public repository, and Git keeps history | Type them at a prompt, or keep them in a password manager |
| `.env` files, `*.pem`, `*.key`, `kubeconfig` files | They hold secrets or give access to a cluster | Only on your PC. `.gitignore` already skips these names |
| `.venv`, `__pycache__` | Local clutter that your PC rebuilds | Only on your PC. `.gitignore` skips them |

Safe to commit: your user names, the public image name, and every file in this project.

**If a secret reaches GitHub, revoke it first.** Delete the token on the site that issued it, or change the password. Do this before anything else. Deleting the file in a new commit does **not** help, because the old commit still holds it and automated scanners copy secrets from public repositories within minutes. After the secret is dead you can clean the history if you want to, but the revoking is what protects you.

## 4.11 Check your work

| Check | Command | You should see |
|---|---|---|
| Identity is set | `git config --global user.name` | Your name |
| One commit exists | `git log --oneline` | One line with your message |
| Code is on GitHub | The address in 4.7, in a private window | The project folders |
| Branch is `main` | `git branch --show-current` | `main` |
| Image is on Docker Hub | The tags page in 4.8, in a private window | Tag `1.0.0` |
| Nothing secret | The two scans in 4.6 | No output |

Next: [5. The Kubernetes manifests](05-kubernetes.md).
