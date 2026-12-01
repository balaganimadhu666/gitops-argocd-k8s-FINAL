# 6. Install and configure Argo CD

**Terminal:** Windows PowerShell. **Folder:** the project folder (`cd $HOME\projects\gitops-argocd-k8s`) unless a step says otherwise.
**Time:** about 20 minutes. **Needs:** a running Minikube cluster ([guide 2](02-windows-setup.md)) and your code on GitHub ([guide 4](04-github.md)).

## 6.1 What Argo CD is

Argo CD is a free, open-source Kubernetes controller that does GitOps. You tell it which Git folder to watch and which namespace to fill. It then keeps the two equal.

This project uses **Argo CD v3.6.1**. When this guide was written, that was the newest stable release. The install command below names the version, so you get the same Argo CD every time.

Argo CD runs as seven pods in the namespace `argocd`:

| Pod | Job |
|---|---|
| `argocd-repo-server` | Clones the Git repository and turns the files into Kubernetes objects. This is the **desired state**. |
| `argocd-application-controller` | Compares the desired state with the **live state**, applies changes, and undoes drift. It runs as a StatefulSet. |
| `argocd-server` | The web page and the API |
| `argocd-redis` | A cache |
| `argocd-dex-server` | Single sign-on (not used here) |
| `argocd-applicationset-controller` | Makes many Applications from a template (not used here) |
| `argocd-notifications-controller` | Sends alerts (not used here) |

## 6.2 Install Argo CD

1. Create the namespace:

   ```powershell
   kubectl create namespace argocd
   ```

   You should see `namespace/argocd created`.

2. Install Argo CD. This is one long command. Copy it as one line:

   ```powershell
   kubectl apply -n argocd --server-side --force-conflicts -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.1/manifests/install.yaml
   ```

   | Part | Meaning |
   |---|---|
   | `-n argocd` | Put everything in the `argocd` namespace. The file itself does not create a namespace, which is why step 1 is needed. |
   | `--server-side` | Let the Kubernetes API server apply the file. Some Argo CD definitions are very large, and the older client-side way cannot store them. Argo CD's own install guide uses this flag. |
   | `--force-conflicts` | Take over fields that another tool set before. It makes running the command a second time safe. |
   | `v3.6.1` in the address | Pins the version. The Argo CD guide uses `stable`, which moves when a new version is released. |

   You should see a long list of lines, one for each object. The last words on each line are `serverside-applied`.

3. Wait until Argo CD is ready. The first start downloads images from the internet, so allow 2 to 5 minutes:

   ```powershell
   kubectl wait --for=condition=Available deployment --all -n argocd --timeout=300s
   kubectl rollout status statefulset/argocd-application-controller -n argocd --timeout=300s
   kubectl get pods -n argocd
   ```

   The first command prints `condition met` for six Deployments. The second reports that the roll out is complete. The third lists seven pods with `READY 1/1` and `STATUS Running`.

   If a pod stays in `ImagePullBackOff` or `ErrImagePull`, Minikube cannot download an image. Check your internet connection and VPN, wait a minute, and run `kubectl get pods -n argocd` again. See [guide 8](08-testing-and-troubleshooting.md).

## 6.3 Open the web page

```powershell
.\scripts\argocd-ui.ps1
```

The script reads the first-login password from the cluster, prints the login, and opens a tunnel from your PC to Argo CD. **Leave this window open.** Closing it closes the tunnel.

1. Open **https://localhost:8443** in your browser.
2. The browser warns that the connection is not private. Argo CD makes its own certificate when it starts, and no authority signed it. On your own PC this is expected. Choose **Advanced**, then continue to `localhost`.
3. Log in with user `admin` and the password the script printed.

If Windows blocks the script, run it like this. It changes nothing permanent:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\argocd-ui.ps1
```

If port 8443 is already in use, pick another: `.\scripts\argocd-ui.ps1 -LocalPort 9443`, and open `https://localhost:9443`.

## 6.4 Change the password and remove the first-login secret

The first password is stored in a Kubernetes Secret named `argocd-initial-admin-secret`. Argo CD's guide says to delete that secret once you have changed the password, because it exists only for the first login.

1. In the Argo CD page, open **User Info** in the left menu, choose **Update Password**, and set a new password.
2. Save the new password in a password manager. Do not write it in a file in this project.
3. Delete the first-login secret (Window 1):

   ```powershell
   kubectl delete secret argocd-initial-admin-secret -n argocd
   ```

From now on `argocd-ui.ps1` still opens the tunnel, but it prints `not shown` instead of a password. Use the one you chose.

If you lose the password, the quickest fix on a practice cluster is to install Argo CD again (steps 1 and 2 of 6.2) and apply the Application again. Your real settings are in Git, so nothing is lost.

## 6.5 The Application file

An **Application** is the object that connects one Git folder to one namespace. It is in [argocd/application.yaml](../argocd/application.yaml). **Do not apply it yet.** You apply it in Test 1 ([guide 7](07-gitops-tests.md)), so that the screenshots show the very first sync.

| Line | What it means |
|---|---|
| `apiVersion: argoproj.io/v1alpha1` | The object type belongs to Argo CD's own API group. |
| `kind: Application` | The type of object. |
| `name: gitops-dashboard` | The name you see in the Argo CD page and in `kubectl get application`. |
| `namespace: argocd` | Applications live in the namespace where Argo CD runs. This is not the namespace of your app. |
| `- resources-finalizer.argocd.argoproj.io` | A safety hook. When you delete the Application, Argo CD first deletes everything it deployed. Without it the app would be left behind. |
| `project: default` | Argo CD groups Applications in projects. `default` allows any repository and any namespace. |
| `repoURL: https://github.com/YOUR_GITHUB_USERNAME/gitops-argocd-k8s.git` | The Git repository to watch. `scripts/configure.ps1` puts your name here. |
| `targetRevision: main` | The branch to follow. Every push to `main` is a new desired state. |
| `path: k8s` | The folder inside the repository that holds the manifests. The `argocd` folder is outside it on purpose, so Argo CD does not try to manage its own Application. |
| `server: https://kubernetes.default.svc` | Which cluster to deploy to. This address always means "the cluster Argo CD runs in". |
| `namespace: gitops-demo` | Where the app is deployed. The files in `k8s/` already say this. This value is the default for objects that do not name a namespace. |
| `automated:` | Turn on automatic sync. Without this block you must press **Sync** yourself. |
| `prune: true` | Delete cluster objects that you removed from Git. |
| `selfHeal: true` | Undo changes made by hand in the cluster. |
| `retry:` | If a sync fails, try again. |
| `limit: 3` | At most 3 retries. |
| `duration: 10s` | Wait 10 seconds before the first retry. |
| `factor: 2` | Double the wait each time (10 s, 20 s, 40 s). |
| `maxDuration: 2m` | Never wait longer than 2 minutes between retries. |

## 6.6 How Argo CD decides what to do

These facts come from Argo CD's documentation for automated sync.

| Setting | Behaviour |
|---|---|
| Checking Git | Argo CD checks the repository every 120 seconds, plus a random delay of up to 60 seconds. A new commit is therefore noticed within about 3 minutes. A webhook from GitHub would make it instant, but a webhook needs an address that GitHub can reach, and Minikube on your PC has none. |
| `automated` | Sync when Git and the cluster differ. |
| `prune: true` | Without it, an object removed from Git stays in the cluster and the Application shows `OutOfSync`. Argo CD will not auto-prune an Application down to zero objects unless `allowEmpty: true` is also set. |
| `selfHeal: true` | Without it, a change made by hand in the cluster is not undone. Argo CD's documentation names 5 seconds as the default self-heal timeout, which is the delay it uses between repeated self-heal attempts. |
| `retry` | A failed automatic sync is not repeated for the same commit unless `retry` is set. This is why the file has it. |
| Rollback | The documentation says a rollback cannot be done on an Application with automated sync on. You roll back by reverting the commit in Git (Test 4). |

**Force Argo CD to look now.** Argo CD documents the annotation `argocd.argoproj.io/refresh` with the values `normal` and `hard`. A hard refresh throws away the cached Git manifests and the cached cluster state before it compares. Argo CD removes the annotation when it finishes.

```powershell
kubectl annotate application gitops-dashboard -n argocd argocd.argoproj.io/refresh=hard --overwrite
```

## 6.7 How to read the Argo CD page

Open an Application to see its tree: the objects Argo CD manages, and under the Deployment its ReplicaSet and Pods. Two badges at the top matter most.

| Sync status | Meaning |
|---|---|
| `Synced` | The cluster equals Git. |
| `OutOfSync` | The cluster differs from Git. With automated sync on, Argo CD is about to fix it. |
| `Unknown` | Argo CD cannot compare. Look for an error, often a wrong `repoURL` or an unreachable repository. |

| Health status | Meaning |
|---|---|
| `Healthy` | Every object works. For the Deployment: all pods are ready. |
| `Progressing` | Not ready yet. This is normal during a rollout. |
| `Degraded` | Something failed. For example, pods cannot start or the Deployment ran past `progressDeadlineSeconds` (120 seconds here). |
| `Missing` | The object is in Git but not yet in the cluster. |

The buttons at the top of the Application page that you will use: **App Details**, **App Diff** (what differs from Git), **Sync Status** (which commit is deployed), **History and Rollback** (every revision Argo CD deployed) and **Refresh**.

Argo CD marks every object it manages with an annotation named `argocd.argoproj.io/tracking-id`. You can see it with `kubectl get deployment gitops-dashboard -n gitops-demo -o yaml`. It is how Argo CD knows what belongs to it.

## 6.8 Private repositories

Keep this repository **public**. Argo CD then needs no password to read it, and nothing in it is secret. If you ever make it private, add the repository in the Argo CD page under **Settings, Repositories**, with a read-only token. The token goes into the page, which stores it as a Kubernetes Secret. Never write it in a file in Git.

## 6.9 Check your work

| Check | Command | You should see |
|---|---|---|
| Seven pods | `kubectl get pods -n argocd` | All `Running`, `READY 1/1` |
| The page opens | `https://localhost:8443` | The Argo CD login page |
| The Application type exists | `kubectl get crd applications.argoproj.io` | One line named `applications.argoproj.io` |

Next: [7. The four GitOps tests](07-gitops-tests.md).
