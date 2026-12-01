# 8. Testing and troubleshooting

**Terminal:** Windows PowerShell. **Folder:** the project folder (`cd $HOME\projects\gitops-argocd-k8s`).
Use this guide when something does not behave as described, and again at the end to check that the whole project works.

## 8.1 The health checklist

Check from the bottom up. A problem in a lower layer breaks everything above it.

| Layer | Check | Command | Healthy result |
|---|---|---|---|
| Tools | Versions print | `git --version`, `docker --version`, `kubectl version --client`, `minikube version` | A version line each |
| Docker | The engine runs | `docker run --rm hello-world` | `Hello from Docker!` |
| Cluster | Minikube runs | `minikube status` | `host: Running`, `kubelet: Running`, `apiserver: Running` |
| Cluster | One node is ready | `kubectl get nodes` | Node `minikube` with `STATUS Ready` |
| Cluster | You talk to the right cluster | `kubectl config current-context` | `minikube` |
| Argo CD | Seven pods run | `kubectl get pods -n argocd` | All `Running`, `READY 1/1` |
| Argo CD | The Application type exists | `kubectl get crd applications.argoproj.io` | One line |
| Application | Git and cluster agree | `kubectl get application gitops-dashboard -n argocd` | `SYNC STATUS Synced`, `HEALTH STATUS Healthy` |
| Application | It follows the latest commit | `kubectl get application gitops-dashboard -n argocd -o jsonpath="{.status.sync.revision}"` | Equals the output of `git rev-parse HEAD` |
| App | Objects exist | `kubectl get all,configmap -n gitops-demo` | 2 Pods `Running 1/1`, Service `80:30080/TCP`, Deployment `2/2` |
| App | The page answers | `minikube service gitops-dashboard -n gitops-demo --url`, then open the address | The dashboard with the status `Live` |
| Git | Nothing is waiting to be pushed | `git status` | `nothing to commit, working tree clean` |
| Image | The tag is public | The Docker Hub tags page in a private window | The tag you deploy |

## 8.2 Collect the facts first

When something fails, run these six commands before you change anything. They show the state, and their output is what anyone who helps you needs.

```powershell
kubectl get application gitops-dashboard -n argocd
kubectl describe application gitops-dashboard -n argocd
kubectl get all,configmap -n gitops-demo
kubectl get events -n gitops-demo --sort-by=.lastTimestamp
kubectl logs -n gitops-demo -l app.kubernetes.io/name=gitops-dashboard --tail=50
kubectl get pods -n argocd
```

Copy the text from the window. Look for the words `Error`, `Failed`, `BackOff`, `Insufficient` and `forbidden`. The last lines of `describe` (the Events) usually name the cause.

## 8.3 Symptom, cause, fix

### Git and Docker Hub

| What you see | Likely cause | What to do |
|---|---|---|
| `git push` says `rejected` and `fetch first` | GitHub has a commit you do not have, for example a file edited on the website | `git pull --rebase origin main`, then `git push` |
| `git push` fails with an authentication error | An old or wrong sign-in is stored, or you typed an account password (GitHub does not accept it for Git) | Open **Credential Manager** in Windows, then **Windows Credentials**, remove the entry that starts with `git:https://github.com`, and push again. Sign in in the browser window ([guide 4](04-github.md), section 4.7). |
| `docker push` says `denied: requested access to the resource is denied` | Not signed in, the user name in the image is not your Docker ID, or the repository does not exist | `docker login`. Check the name you gave `-DockerHubUser`. Create the repository ([guide 3](03-app-and-docker.md), section 3.6). |
| Docker says it cannot connect to the daemon or the engine | Docker Desktop is not running | Start Docker Desktop and wait until the engine runs. |
| `build-and-push.ps1` rejects `-Version` | The version must look like `1.0.0` (three numbers) | Use `1.0.0`, `1.1.0` and so on. |
| `configure.ps1` says the Docker Hub name is invalid | Capital letters, or fewer than 4 characters | Docker Hub names are lowercase letters and digits, 4 to 30 characters. |

### Install and start of Argo CD

| What you see | Likely cause | What to do |
|---|---|---|
| The install says `metadata.annotations: Too long` | The command was run without `--server-side` | Run the install command from [guide 6](06-argocd.md), section 6.2, exactly as written. |
| `kubectl wait` ends with `timed out` | Pods are still downloading images | `kubectl get pods -n argocd`. Wait and run the wait command again. Check your internet and VPN. |
| Argo CD pods show `ImagePullBackOff` or `ErrImagePull` | The cluster cannot download an image | Check your internet and VPN. Wait a minute. `kubectl describe pod POD_NAME -n argocd` names the image. |
| A pod stays `Pending` or the cluster feels stuck | Not enough memory or CPU | `kubectl describe pod POD_NAME -n argocd` and look for `Insufficient`. Close other programs, or start again with more memory: `minikube delete`, then `minikube start --driver=docker --cpus=2 --memory=4096` ([guide 2](02-windows-setup.md)), and install Argo CD again. |
| The browser warns that the connection is not private | Argo CD makes its own certificate | Expected on your PC. Choose **Advanced** and continue to `localhost`. |
| `unable to listen on port 8443` | Another program, or an older tunnel window, uses the port | Close the older window, or use another port: `.\scripts\argocd-ui.ps1 -LocalPort 9443` and open `https://localhost:9443`. |
| The Argo CD page does not load, or the connection is refused | The tunnel window was closed | Run `.\scripts\argocd-ui.ps1` again and keep the window open. |
| You forgot the Argo CD password | The first-login secret is deleted | Install Argo CD again ([guide 6](06-argocd.md), sections 6.2 and 6.4) and apply the Application again. Your real settings are in Git. |

### The Application in Argo CD

| What you see | Likely cause | What to do |
|---|---|---|
| `Unknown`, or `ComparisonError` | Argo CD cannot read the repository: a typo in `repoURL`, a private repository, a wrong branch or path | Read the message: `kubectl get application gitops-dashboard -n argocd -o jsonpath="{.status.conditions[*].message}"`. It usually mentions `authentication required` or `repository not found`. Open the address in a private browser window. Fix the file, then `kubectl apply -f argocd/application.yaml`. |
| `OutOfSync` for a few minutes | Argo CD checks Git about every 3 minutes | Wait, or force it: `kubectl annotate application gitops-dashboard -n argocd argocd.argoproj.io/refresh=hard --overwrite` |
| `OutOfSync` stays, or the sync failed | The sync ran and returned an error | `kubectl get application gitops-dashboard -n argocd -o jsonpath="{.status.operationState.message}"` shows it. The Events in `describe` add detail. |
| You pushed, but nothing changed | Only a local commit exists | `git status` and `git log --oneline`. Run `git push`. Compare with the commit on GitHub. |
| The cluster does not follow the latest commit | Argo CD has not looked yet | Compare `git rev-parse HEAD` with the `status.sync.revision` check in 8.1. Use the hard refresh above. |
| `Degraded` | A Pod cannot start, or a rollout ran past its 120-second deadline | Follow "The app in Kubernetes" below. |
| Self-healing does not undo your manual change | `selfHeal` is missing from the Application | `kubectl get application gitops-dashboard -n argocd -o jsonpath="{.spec.syncPolicy}"` must show `selfHeal` as `true`. Reapply `argocd/application.yaml` if it does not. |

### The app in Kubernetes

| What you see | Likely cause | What to do |
|---|---|---|
| `ImagePullBackOff` or `ErrImagePull` in `gitops-demo` | Wrong image name or tag, the image was not pushed, the repository is private, or no internet | `kubectl describe pod POD_NAME -n gitops-demo` shows the image and the error. Compare it with Docker Hub in a private window. Fix the file in Git and push. To retry at once, delete the Pod: `kubectl delete pod POD_NAME -n gitops-demo` (the Deployment starts a new one). |
| `CrashLoopBackOff` | The container starts and stops again | `kubectl logs POD_NAME -n gitops-demo --previous` shows why it stopped. |
| A Pod stays `Pending` | No node has enough free memory or CPU | `kubectl describe pod POD_NAME -n gitops-demo` and look for `FailedScheduling` and `Insufficient`. Free resources, or restart Minikube with more memory. |
| The Deployment has 0 Pods and the events say `violates PodSecurity` | The security settings were removed or changed in the Pod template | `kubectl get events -n gitops-demo --sort-by=.lastTimestamp` names the rule. Put the setting back in Git, or revert the commit that removed it. |
| A Pod is `Running` but `READY 0/1` | The readiness probe fails | `kubectl describe pod POD_NAME -n gitops-demo`, look for `Readiness probe failed`. Read the logs. |
| The last state of a Pod says `OOMKilled` | It used more memory than its limit (192 MiB) | Raise `memory:` under `limits:` in `k8s/deployment.yaml`, commit and push. |
| A rollout does not finish | The new Pod never becomes ready | `kubectl rollout status deployment/gitops-dashboard -n gitops-demo`. After 120 seconds it reports `exceeded its progress deadline`. Find the cause in the new Pod. The old Pods keep serving, so the page stays up. |

### The dashboard in your browser

| What you see | Likely cause | What to do |
|---|---|---|
| The status shows `Offline, retrying` | The `minikube service ... --url` window was closed, the cluster stopped, or no Pod is ready | Start the tunnel again: `minikube service gitops-dashboard -n gitops-demo --url`. Check `minikube status` and the Pods. |
| Only one Pod appears | You use `kubectl port-forward`, which sticks to one Pod, or only one replica runs | Use `minikube service ... --url`. Check `kubectl get pods -n gitops-demo`. |
| The banner or theme changes late | Argo CD needs up to about 3 minutes, then Kubernetes needs time to refresh the mounted files | Wait up to about five minutes. Check the file inside the Pod: `kubectl exec -n gitops-demo deploy/gitops-dashboard -- cat /etc/gitops-config/theme` |

### Minikube, kubectl and Windows

| What you see | Likely cause | What to do |
|---|---|---|
| `Unable to connect to the server`, or `connectex` | The cluster is stopped | Start Docker Desktop, then `minikube start` |
| After a restart nothing works | Docker Desktop and the cluster do not start with Windows | The daily routine: [guide 2](02-windows-setup.md), section 2.11 |
| Commands act on the wrong cluster | Another kubectl context is active | `kubectl config current-context`, then `kubectl config use-context minikube` |
| PowerShell says running scripts is disabled | Windows blocks scripts by default | `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\NAME.ps1` |
| `kubectl` or `minikube` is not recognized | The window is older than the install | Open a new PowerShell window |

If your problem is not in these tables, run the six commands in 8.2 and read the Events at the end of `describe`. They name the cause in most cases.

## 8.4 Clean up and start again

| Goal | Command | Result |
|---|---|---|
| Remove only the app | `kubectl delete -f argocd/application.yaml` | Argo CD deletes everything it deployed, including the namespace `gitops-demo`, then the Application. It can take a minute. |
| Pause the cluster | `minikube stop` | Frees memory. Nothing is lost. `minikube start` brings it back. |
| Start from zero | `minikube delete` | Deletes the whole cluster, Argo CD included. Then repeat [guide 2](02-windows-setup.md), section 2.9, and [guide 6](06-argocd.md). Your files and repositories stay. |

## 8.5 Final acceptance checklist

The project is finished when you can tick every line, using only what you can see on your own screen.

- [ ] `minikube status` shows `Running`, and `kubectl get pods -n argocd` shows 7 running pods.
- [ ] The repository is public on GitHub and contains `k8s/`, `argocd/`, `src/`, `docs/` and `scripts/`.
- [ ] The image tags you deploy are on Docker Hub and public.
- [ ] The Application `gitops-dashboard` shows `Synced` and `Healthy`.
- [ ] The dashboard shows 2 Pods and the version `1.0.0` (Test 1).
- [ ] You changed the banner and the theme **only** with a Git commit, and no Pod restarted (Test 2A).
- [ ] You released `1.1.0` with one commit and watched the rolling update (Test 2B).
- [ ] You scaled to 5 replicas by hand and Argo CD put it back to 2. You deleted the Service and it came back (Test 3).
- [ ] You rolled back with `git revert` and the dashboard shows `1.0.0` again (Test 4).
- [ ] The screenshots from [7](07-gitops-tests.md) are in `screenshots/`.
- [ ] The scans in [guide 4](04-github.md), section 4.6, find no secrets.
- [ ] You can explain, without notes, why the cluster pulls from Git and why a manual change disappears.
