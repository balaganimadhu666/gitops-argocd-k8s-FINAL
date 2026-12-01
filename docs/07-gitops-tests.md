# 7. The four GitOps tests

**Terminal:** Windows PowerShell. **Folder:** the project folder (`cd $HOME\projects\gitops-argocd-k8s`) unless a step says otherwise.
**Time:** about 90 minutes for all four tests. Most of it is waiting for a build or a rollout.

These tests prove the four promises of GitOps:

| Test | Question | What you change |
|---|---|---|
| 1. Initial deployment | Can Argo CD build the whole app from Git alone? | Nothing. You apply the Application once. |
| 2. Automatic update | Does a `git push` change the cluster by itself? | 2A a ConfigMap value, 2B the image tag |
| 3. Self-healing | Does Argo CD undo changes made by hand? | The live cluster, with `kubectl` |
| 4. Version management | Can you see every release and go back? | `git revert` |

Test 5 is optional and shows pruning.

## Before you start

All of this must be true. Each line points to the guide that sets it up.

| Check | Command | You should see | Guide |
|---|---|---|---|
| Docker Desktop is running | `docker --version` | A version line | [2](02-windows-setup.md) |
| The cluster is running | `minikube status` | `host: Running`, `kubelet: Running`, `apiserver: Running` | [2](02-windows-setup.md) |
| Argo CD is installed | `kubectl get pods -n argocd` | 7 pods, all `Running` | [6](06-argocd.md) |
| The image is on Docker Hub | Open `https://hub.docker.com/r/YOUR_DOCKERHUB_USERNAME/gitops-dashboard/tags` in a private browser window | Tag `1.0.0` is listed | [4](04-github.md) |
| Your code is on GitHub | Open `https://github.com/YOUR_GITHUB_USERNAME/gitops-argocd-k8s` in a private browser window | The folders `k8s`, `argocd`, `src` | [4](04-github.md) |
| Your names are in the files | `Select-String -Path k8s\deployment.yaml,argocd\application.yaml -Pattern "YOUR_"` | No output (no placeholder is left) | [4](04-github.md) |

### Set up three PowerShell windows

Use Windows Terminal and open tabs with the `+` button. In every new tab, run `cd $HOME\projects\gitops-argocd-k8s` first.

| Window | Purpose | Command | Leave it open? |
|---|---|---|---|
| 1. Commands | `git`, `kubectl`, `docker`, scripts | (your commands) | Yes |
| 2. Argo CD | Opens the Argo CD page at `https://localhost:8443` | `.\scripts\argocd-ui.ps1` | Yes |
| 3. The app | Opens the dashboard page (start it in Test 1, step 7) | `minikube service gitops-dashboard -n gitops-demo --url` | Yes |

Keep two browser tabs next to your terminal: Argo CD, and the dashboard.

### How long to wait

| What happens | How long |
|---|---|
| Argo CD notices a new commit in GitHub | Up to about 3 minutes. Argo CD checks every 120 seconds plus up to 60 seconds of random delay. |
| Argo CD notices a commit right away | When you force a refresh (see below) |
| A changed ConfigMap reaches the pods | Usually about a minute or two. Kubernetes only promises "eventually". |
| A rolling update of 2 pods | About a minute |

**Force Argo CD to look at GitHub now** (Window 1):

```powershell
kubectl annotate application gitops-dashboard -n argocd argocd.argoproj.io/refresh=hard --overwrite
```

`refresh=hard` tells Argo CD to throw away what it remembers about Git and the cluster and read both again. Argo CD removes the annotation itself when it is done. The Application page also has a **Refresh** button. If a push does not show up after you press it, use the command.

## Screenshots

Take each screenshot with **Windows key + Shift + S** and save it in the `screenshots` folder with the name shown. [screenshots/README.md](../screenshots/README.md) lists all names.

---

## Test 1: Initial deployment

**Objective.** Show that Argo CD creates the whole application from Git, and that you applied nothing by hand.

1. **Check the prerequisites** (Window 1):

   ```powershell
   minikube status
   kubectl get nodes
   kubectl get pods -n argocd
   ```

   You should see one node named `minikube` with status `Ready`, and seven pods in `argocd` with status `Running`.

2. **Create the Argo CD Application** (Window 1). This is the only thing you apply by hand in this whole project:

   ```powershell
   kubectl apply -f argocd/application.yaml
   ```

   You should see `application.argoproj.io/gitops-dashboard created`.

3. **Open Argo CD.** In Window 2 run `.\scripts\argocd-ui.ps1`. Open `https://localhost:8443` in the browser, accept the certificate warning, and log in as `admin` with the password the script prints. Click the `gitops-dashboard` tile.

4. **Watch the sync.** The first sync starts within seconds. Argo CD creates the objects in a fixed order: Namespace, ConfigMap, Service, Deployment. The status badges change from `OutOfSync` / `Missing` to `Synced`, and from `Progressing` to `Healthy` once both pods are ready. The tree ends with the Deployment, one ReplicaSet and two Pods.

   **Screenshot:** the whole tree with `Synced` and `Healthy` visible. Save it as `screenshots/01-argocd-app-synced-healthy.png`.

5. **Check from the command line** (Window 1):

   ```powershell
   kubectl get application gitops-dashboard -n argocd
   kubectl get all,configmap -n gitops-demo
   ```

   You should see:
   - The Application with `SYNC STATUS` `Synced` and `HEALTH STATUS` `Healthy`.
   - Two Pods whose names start with `gitops-dashboard-`, `READY 1/1`, `STATUS Running`.
   - A Service `gitops-dashboard`, type `NodePort`, port `80:30080/TCP`.
   - A Deployment with `READY 2/2`, one ReplicaSet, and the ConfigMap `gitops-dashboard-config`.

6. **Check the image and the config in the cluster** (Window 1):

   ```powershell
   kubectl get deployment gitops-dashboard -n gitops-demo -o "jsonpath={.spec.template.spec.containers[0].image}"
   kubectl get configmap gitops-dashboard-config -n gitops-demo -o "jsonpath={.data.theme}"
   ```

   The first prints `YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0` with your own name. The second prints `indigo`.

7. **Open the dashboard.** In Window 3 run:

   ```powershell
   minikube service gitops-dashboard -n gitops-demo --url
   ```

   It prints an address like `http://127.0.0.1:` followed by a port number. **Leave the window open.** With the Docker driver on Windows the tunnel only works while that window runs. Open the address in the browser and add `/?poll=1` at the end, so the page asks for news every second.

   You should see:
   - The banner message from `k8s/configmap.yaml`, the label `minikube`, and the big version `1.0.0`.
   - `2 pods` in the list "Pods answering requests". The two names match `kubectl get pods`.
   - The status `Live`, and Liveness and Readiness both showing a healthy state.
   - In "This release": the Git commit, the build date and the namespace `gitops-demo`.

   **Screenshot:** the whole page. Save it as `screenshots/02-dashboard-v1.0.0.png`.

**How to verify.** Steps 5 and 6 are the proof: the Application is `Synced` and `Healthy`, the image tag is the one in Git, and the page shows the same version.

**What it proves.** Nothing was deployed by hand. Argo CD read `k8s/` from GitHub and created every object. If you delete the cluster, the same one command rebuilds the app.

---

## Test 2: Automatic update

Two kinds of change travel the same road: a **config change** (2A, no build) and a **new image version** (2B).

### Test 2A: change the ConfigMap

**Objective.** Show that a `git push` changes the running app without a build and without restarting a pod.

1. Open `k8s/configmap.yaml` (`code k8s\configmap.yaml`) and change two lines. Keep the quotation marks.

   ```yaml
   banner_message: "Banner changed in Git. No image build and no pod restart."
   theme: "emerald"
   ```

2. Check that exactly those two lines changed (Window 1):

   ```powershell
   git diff
   ```

3. Commit and push:

   ```powershell
   git add k8s/configmap.yaml
   git commit -m "Change banner text and theme"
   git push
   ```

4. Force Argo CD to look now (the refresh command from the top of this page). In Argo CD you should see the ConfigMap go `OutOfSync` for a moment and then `Synced`. The header of the Application shows the new commit.

   **Screenshot:** the Application page after the sync. Save it as `screenshots/03-argocd-synced-after-config-change.png`.

5. Watch the dashboard. Within about a minute or two the banner shows your new text and the colours turn green. The change log shows two lines: `Theme changed from indigo to emerald.` and `Banner message changed to "Banner changed in Git. No image build and no pod restart."`.

   **Screenshot:** the whole page. Save it as `screenshots/04-dashboard-new-theme.png`.

6. **Verify that no pod restarted** (Window 1):

   ```powershell
   kubectl get pods -n gitops-demo
   kubectl get configmap gitops-dashboard-config -n gitops-demo -o "jsonpath={.data.theme}"
   ```

   The pod names and `AGE` are the same as before, `RESTARTS` is `0`, and the theme prints `emerald`.

**What it proves.** Git changed the ConfigMap, Argo CD applied it, and Kubernetes copied the new files into the running pods. The app reads those files on every request, so it needs no restart. Kubernetes documents that mounted ConfigMap files update "eventually", which is why this takes a minute or two.

### Test 2B: release a new image version

**Objective.** Show a full release: new code, a new image tag, a rolling update with no downtime.

1. **Make a visible code change.** Open `src\frontend\index.html`. On line 60, find `Each request goes to one pod.` and add a sentence after it:

   ```html
   <p class="hint">Each request goes to one pod. This sentence is new in version 1.1.0. A pod that stops answering is marked silent, then removed from the list.</p>
   ```

2. **Commit the code change** (Window 1):

   ```powershell
   git add src/frontend/index.html
   git commit -m "Add a release note to the pod list hint"
   ```

3. **Build and push version 1.1.0.** You must be logged in to Docker Hub (`docker login`).

   ```powershell
   .\scripts\build-and-push.ps1 -DockerHubUser YOUR_DOCKERHUB_USERNAME -Version 1.1.0 -Push
   ```

   You should see `Building YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.1.0` with the commit, a `docker build` log, an image table, and at the end `Pushed.` with a link to the tags page.

4. **Change the version in Git.** Open `k8s/deployment.yaml` and change the image tag on the `image:` line from `1.0.0` to `1.1.0`. Check with `git diff` that this is the only change.

5. **Commit and push.** Use exactly this message. Test 4 searches for it.

   ```powershell
   git add k8s/deployment.yaml
   git commit -m "Deploy 1.1.0"
   git push
   ```

6. **Watch the rollout.** Force a refresh. In Window 1 run:

   ```powershell
   kubectl get pods -n gitops-demo -w
   ```

   You should see a third pod start (`ContainerCreating`, then `Running`, `READY 1/1`), then an old pod go to `Terminating`. This repeats once more. There are always at least two ready pods, because the Deployment sets `maxUnavailable: 0`. Press **Ctrl+C** to stop watching.

   In the dashboard, watch the change log:
   - `New pod ... started on version 1.1.0.` (two times)
   - `Pod ... stopped answering (it ran version 1.0.0).` (two times, a few seconds after each old pod stops)
   - `Release complete: every pod now runs 1.1.0 (was 1.0.0).`

   The big number changes to `1.1.0` by itself. Reload the page (F5) to see the new sentence in the pod list hint.

   **Screenshots:** the Argo CD tree with the new ReplicaSet, saved as `screenshots/05-argocd-rollout-1.1.0.png`, and the dashboard, saved as `screenshots/06-dashboard-v1.1.0.png`.

7. **Verify** (Window 1):

   ```powershell
   kubectl rollout status deployment/gitops-dashboard -n gitops-demo
   kubectl get replicaset -n gitops-demo
   kubectl get deployment gitops-dashboard -n gitops-demo -o wide
   ```

   You should see `successfully rolled out`, two ReplicaSets (the new one with `DESIRED 2`, the old one with `DESIRED 0`), and the image ending in `:1.1.0` in the `IMAGES` column.

**What it proves.** A release is a Git commit. You changed one tag, and Argo CD rolled it out with no downtime. The old ReplicaSet is kept at zero pods, which is what makes a rollback fast.

---

## Test 3: Self-healing

**Objective.** Show that Argo CD undoes changes made by hand, because Git is the truth and `selfHeal: true` is set.

Keep the dashboard open and, in Window 1, run `kubectl get pods -n gitops-demo -w`. Use a second Window 1 tab for the commands below.

### Test 3A: someone scales the app by hand

```powershell
kubectl scale deployment gitops-dashboard -n gitops-demo --replicas=5
```

You should see `deployment.apps/gitops-dashboard scaled`, then three extra pods start in the watch window. Argo CD notices that the live Deployment differs from Git (`replicas: 2`), and the Application shows `OutOfSync`. Argo CD usually heals it within a few seconds. It scales back to two, and the extra pods go to `Terminating`.

**Screenshot:** the watch window with the extra pods, or the Argo CD page showing `OutOfSync`. Save it as `screenshots/07-self-heal-scale.png`.

**Verify:**

```powershell
kubectl get deployment gitops-dashboard -n gitops-demo
kubectl get application gitops-dashboard -n argocd
```

`READY` is `2/2` and the Application is `Synced` again.

### Test 3B: someone deletes the Service

```powershell
kubectl delete service gitops-dashboard -n gitops-demo
kubectl get service -n gitops-demo
```

After a few seconds the Service is back, with a very small `AGE` and the same `80:30080/TCP`. Argo CD recreated it from Git.

The tunnel in Window 3 may stop working because the old Service is gone. If the dashboard shows `Offline, retrying`, press **Ctrl+C** in Window 3 and run the `minikube service` command again.

**Screenshot:** the Argo CD page or the command output showing the new Service. Save it as `screenshots/08-self-heal-service.png`.

### Test 3C: a pod is deleted (a different kind of healing)

```powershell
kubectl get pods -n gitops-demo
kubectl delete pod POD_NAME -n gitops-demo
```

Replace `POD_NAME` with one name from the list. A new pod appears at once. The dashboard logs `New pod ... started on version 1.0.0.` and, a few seconds later, `Pod ... stopped answering`.

**This is not Argo CD.** The ReplicaSet inside Kubernetes keeps the number of pods at two. Argo CD had nothing to do, because the Deployment in the cluster still equals the Deployment in Git. Remember the difference:

| Who heals | What | Example |
|---|---|---|
| Kubernetes (ReplicaSet) | Missing or crashed pods | Test 3C |
| Argo CD (self-heal) | Objects that differ from Git | Tests 3A and 3B |

### Test 3D (optional): someone edits the ConfigMap by hand

```powershell
kubectl create configmap gitops-dashboard-config -n gitops-demo --from-literal=environment=hacked --from-literal=banner_message="Changed by hand with kubectl" --from-literal=theme=rose --dry-run=client -o yaml | kubectl apply -f -
kubectl get configmap gitops-dashboard-config -n gitops-demo -o "jsonpath={.data.theme}"
```

The second command prints `rose` right away. Run it again after 10 to 30 seconds. It prints `indigo`, or whatever theme is in Git, because Argo CD restored it. The page may never show the hand-made change. Argo CD can fix the ConfigMap faster than Kubernetes copies files into the pods. That is fine, and the command output is your proof.

**What Test 3 proves.** The cluster cannot drift away from Git for long. Fixing a problem by hand does not stick. You fix it in Git.

Argo CD only compares the fields that are written in your Git files. If you add something Git does not mention (for example an extra label), Argo CD leaves it alone.

---

## Test 4: Version management

**Objective.** Show that every release is recorded, that you can see which version runs, and that you can go back by using Git.

1. **Read the history in Git** (Window 1):

   ```powershell
   git log --oneline -n 8
   ```

   You should see your commits, including `Deploy 1.1.0`. Each commit is a change you can inspect (`git show COMMIT_ID`) and undo.

2. **Read the history in Argo CD.** Open the Application and click **History and Rollback**. You should see a row for each revision Argo CD deployed, with the commit ID and the time. In this project the **Rollback** action is not available. Argo CD's documentation says a rollback cannot be done while automated sync is on, and Git would win at the next sync anyway.

   **Screenshot:** the history page. Save it as `screenshots/09-argocd-history.png`.

3. **Roll back the GitOps way.** Find the release commit and revert it:

   ```powershell
   git log --oneline --grep "Deploy 1.1.0"
   git revert --no-edit COMMIT_ID
   git push
   ```

   Replace `COMMIT_ID` with the short ID printed by the first command. Git creates a new commit with the message `Revert "Deploy 1.1.0"` that changes the image tag back to `1.0.0`.

4. **Watch the rollback.** Force a refresh. The same rolling update runs in the other direction. The dashboard logs `Release complete: every pod now runs 1.0.0 (was 1.1.0).` and the big number shows `1.0.0`.

   **Screenshot:** the dashboard. Save it as `screenshots/10-dashboard-after-rollback.png`.

5. **Verify** (Window 1):

   ```powershell
   kubectl get deployment gitops-dashboard -n gitops-demo -o "jsonpath={.spec.template.spec.containers[0].image}"
   git log --oneline -n 3
   ```

   The image ends in `:1.0.0`, and the top commit is the revert.

6. **Roll forward again (optional).** Revert the revert and push:

   ```powershell
   git revert --no-edit HEAD
   git push
   ```

   Version `1.1.0` returns. The history now shows every step, and nothing was erased.

7. **See the image versions on Docker Hub.** Open `https://hub.docker.com/r/YOUR_DOCKERHUB_USERNAME/gitops-dashboard/tags`. Both `1.0.0` and `1.1.0` are there. Image tags are never overwritten, so a rollback always finds the exact image it used before.

   **Screenshot:** the tags page. Save it as `screenshots/11-dockerhub-tags.png`.

8. **Mark a release in Git (optional).** A tag gives a release a name you can find later:

   ```powershell
   git tag -a v1.1.0 -m "Release 1.1.0" COMMIT_ID
   git push origin v1.1.0
   ```

**What it proves.** Version control is the release record. Three things always agree: the commit, the image tag, and what the dashboard shows. A rollback is a normal commit that you can review.

---

## Test 5 (optional): Pruning

**Objective.** Show that something removed from Git is removed from the cluster, because `prune: true` is set.

1. Remove the Service from Git:

   ```powershell
   git rm k8s/service.yaml
   git commit -m "Remove the Service (prune test)"
   git push
   ```

2. Force a refresh. Argo CD deletes the Service, and the Application stays `Synced`. Check:

   ```powershell
   kubectl get service -n gitops-demo
   ```

   You should see `No resources found in gitops-demo namespace.` The dashboard goes `Offline, retrying`.

   **Screenshot:** the Argo CD page or the command output. Save it as `screenshots/12-prune-service-removed.png`.

3. Put it back:

   ```powershell
   git revert --no-edit HEAD
   git push
   ```

   After the next sync the Service is back. Restart the tunnel in Window 3 if the dashboard does not reconnect.

---

## Test checklist

| Test | Done | Evidence |
|---|---|---|
| 1. Initial deployment | | Screenshots 01, 02 |
| 2A. Config change | | Screenshots 03, 04; pods not restarted |
| 2B. New version | | Screenshots 05, 06; `successfully rolled out` |
| 3. Self-healing | | Screenshots 07, 08; `READY 2/2` again |
| 4. Version management | | Screenshots 09, 10, 11; image back to `:1.0.0` |
| 5. Pruning (optional) | | Screenshot 12 |

If a step does not behave as described, go to [8. Testing and troubleshooting](08-testing-and-troubleshooting.md).
