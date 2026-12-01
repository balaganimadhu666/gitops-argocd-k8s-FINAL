# Interview preparation

Model answers for interviews about this project. They describe the project as it is built in the guides.

**Use them honestly.** Put every answer in your own words. Run Tests 1 to 4 ([guide 7](../docs/07-gitops-tests.md)) before the interview, and say "in my tests" only about things you really did and saw. If you changed something, change the answer. If you do not know something, say so and say how you would find out. That is a good answer too.

**Contents**

1. [The 2-minute explanation](#1-the-2-minute-explanation)
2. [The 5-minute explanation](#2-the-5-minute-explanation)
3. [The architecture, explained](#3-the-architecture-explained)
4. [Why these technologies](#4-why-these-technologies)
5. [The 50 questions](#5-the-50-questions): [beginner 1 to 20](#51-beginner-questions-1-to-20), [intermediate 21 to 38](#52-intermediate-questions-21-to-38), [advanced 39 to 50](#53-advanced-questions-39-to-50)
6. [Real-world applications](#6-real-world-applications)
7. [Limitations](#7-limitations)
8. [Future enhancements](#8-future-enhancements)
9. [Facts to have ready](#9-facts-to-have-ready)

---

## 1. The 2-minute explanation

Say it slowly. It is about 280 words.

> I built a complete GitOps workflow on my own Windows PC, using only free tools.
>
> A small web app, the GitOps Dashboard, runs in a local Kubernetes cluster called Minikube. Argo CD deploys it from my GitHub repository. I never run `kubectl apply` on the app. I change a file, commit and push, and the cluster follows.
>
> The repository is the source of truth. It holds the app code and four Kubernetes manifests: a namespace, a ConfigMap, a Deployment with two replicas, and a Service. I package the app with a multi-stage Dockerfile, run it as a non-root user, and push fixed version tags, 1.0.0 and later 1.1.0, to Docker Hub. Argo CD runs inside the cluster. About every three minutes it pulls the repository, compares Git with what is running, and applies the difference. Automated sync, pruning and self-healing are on.
>
> I ran four tests. First, I applied one Application file and Argo CD created everything. Second, I changed the banner and theme in the ConfigMap and pushed, and the page changed without a restart. Then I released 1.1.0 by changing one image tag and watched a rolling update with no downtime. Third, I scaled the Deployment by hand and deleted the Service, and Argo CD put both back. Fourth, I reverted the release commit and the cluster went back to 1.0.0, with the whole history kept in Git.
>
> This matters because every change is a reviewable commit, a rollback is one revert, nothing outside the cluster needs cluster credentials, and nobody can fix production by hand and leave it that way. The limits are that it is one local node, Argo CD polls instead of using a webhook, and I build the image with a script. Next I would add a CI pipeline, separate environments, and secret management.

---

## 2. The 5-minute explanation

About 700 words. The times are a guide. If you demo live, shorten the talking and let the dashboard show the change.

**0:00 The problem (30 seconds)**

> Deploying by hand, or with a script someone runs, has three weaknesses. There is no clear record of what changed and why. Going back is slow and error-prone. And the cluster slowly drifts away from what anyone wrote down, because people fix things directly. A push pipeline also needs credentials to the cluster, so a leaked pipeline secret can mean a compromised cluster.

**0:30 The idea (45 seconds)**

> GitOps answers this with four ideas. The desired state is declarative, written as YAML. It is versioned in Git, so there is a full history. A program pulls it automatically, so nobody pushes into the cluster. And that program keeps reconciling: if the cluster differs from Git, it corrects the cluster. The result is that Git is the single source of truth, and a deployment is a commit.

**1:15 What I built (60 seconds)**

> There are three places. My PC, where I edit and build. GitHub, which holds the code and the manifests. And Docker Hub, which holds the images. Inside the Minikube cluster there are two namespaces: `argocd`, where Argo CD runs, and `gitops-demo`, where my app runs.
>
> The app is a small Flask dashboard that shows its version, which pods answer each request, and the settings it reads from a ConfigMap. I built it so every GitOps action is visible on a web page instead of only in a terminal.

**2:15 How Argo CD is set up (45 seconds)**

> One Application object tells Argo CD what to do: watch the `k8s` folder on the `main` branch of my repository, and deploy it into the `gitops-demo` namespace. Automated sync is on, with prune, so deleted files are deleted from the cluster, and self-heal, so manual changes are undone. A retry policy handles failed syncs. The Application file sits outside the `k8s` folder on purpose, so Argo CD does not manage its own Application.

**3:00 The four tests (90 seconds)**

> Test one: I apply the Application file once. Argo CD creates the namespace, ConfigMap, Service and Deployment, and the status goes to Synced and Healthy.
>
> Test two has two parts. I change the banner and theme in the ConfigMap and push. The page changes without restarting a pod, because the app reads the mounted files on every request. Then I build image 1.1.0, change the tag in the Deployment, and push. Kubernetes starts a new pod, waits until it is ready, removes an old one, and repeats, so there are always two pods serving.
>
> Test three: I scale the Deployment to five by hand and delete the Service. Argo CD sees that the cluster differs from Git and restores both. I also delete a pod, and here it is Kubernetes, not Argo CD, that replaces it. I can explain that difference.
>
> Test four: I revert the release commit. A normal commit changes the tag back to 1.0.0 and the cluster rolls back. Git shows every step.

**4:30 Security, limits, next steps (30 seconds)**

> The container runs as a non-root user with a read-only file system and all Linux capabilities dropped. The namespace enforces the restricted Pod Security level. The repository contains no secrets. The limits are one local node, a polling delay of about three minutes, and a manual image build. Next I would add a CI pipeline that builds the image and opens a pull request for the tag change, then environments with Kustomize, and secret management.

---

## 3. The architecture, explained

Have the picture ([docs/architecture.png](../docs/architecture.png)) open. The numbers are the numbers in the picture.

**Three places hold things.**

| Place | Holds | Read by |
|---|---|---|
| Your PC | The working folder | You |
| GitHub | Code, `k8s/` manifests, the `argocd/` Application | Argo CD |
| Docker Hub | Images, one tag per version | The node, when it starts a pod |

**The flow.**

1. **`git push`.** Code and manifests go to GitHub, branch `main`.
2. **`docker push`.** A new image version goes to Docker Hub, for example 1.1.0.
3. **Argo CD pulls.** Its repo-server clones the repository about every three minutes.
4. **Desired state.** The repo-server renders the files in `k8s/` into objects and hands them to the application controller.
5. **Apply.** The controller compares desired and live state and applies the difference: sync, and prune for removed files.
6. **Watch.** The controller keeps watching the live objects. If one changes outside Git, it reverts it. That is self-healing.
7. **Image pull.** The kubelet on the node pulls the image tag named in the Deployment.
8. **Use the app.** A browser reaches the Service on NodePort 30080 (through `minikube service --url` on Windows).
9. **Use Argo CD.** The browser opens the Argo CD page over HTTPS through a tunnel on port 8443.

**Two kinds of change use the same road.**

| Change | You edit | Result |
|---|---|---|
| Release | The image tag in `k8s/deployment.yaml` (after pushing the image) | Rolling update, pod by pod |
| Configuration | A value in `k8s/configmap.yaml` | Mounted files update. No pod restarts. |

**Who does what inside the cluster.** Argo CD decides *what should exist* and makes the objects match Git. Kubernetes itself keeps the *pods* running: the ReplicaSet replaces a deleted pod, the kubelet restarts a container whose liveness probe fails, the scheduler picks the node, and the Service spreads connections over the ready pods.

**What happens when something is down.** Running pods keep running without Git or Argo CD. If GitHub is unreachable, Argo CD cannot see new commits. If Argo CD is down, there is no sync and no self-healing until it is back.

---

## 4. Why these technologies

| Choice | Why it fits this project | Alternatives | Trade-off |
|---|---|---|---|
| Argo CD | Pull-based GitOps with an Application model and a web page that shows sync, health, diff and history. A CNCF graduated project. | Flux (also CNCF graduated, a set of small controllers, no full UI by default). A CI tool that runs `kubectl apply` (push). | One more thing to run (seven pods). It needs cluster-wide permissions, so it must be secured. |
| Minikube with the Docker driver | Free, one command, runs the real Kubernetes API on a laptop. | kind, k3d, Docker Desktop's Kubernetes, a cloud cluster. | One node only. On Windows, NodePort needs a tunnel window. |
| Plain YAML manifests | You can read every field. No template language to learn. | Helm, Kustomize. | No per-environment variants without more tooling. |
| Docker multi-stage image on `python:3.13-slim` | Small, no build tools in the final image, Debian-based so Python packages install normally. | Alpine (smaller, but uses musl, which can break some packages). Distroless (smaller still, no shell, harder to debug). | Larger than Alpine or distroless. |
| Docker Hub, public repository | Default registry, free, no pull credentials needed in the cluster. | GitHub Container Registry, Quay, a private registry. | Public images only. Anonymous pulls are rate limited by Docker Hub. |
| GitHub, public repository | Free, widely used, Argo CD reads it without credentials. | GitLab, Bitbucket (Argo CD supports any Git host). | Nothing secret may be stored in it. |
| Flask with gunicorn | Small, readable Python. Gunicorn is a production server. Flask's built-in server is for development only. | FastAPI, Node.js, Go. | Python is slower than Go. It does not matter for a demo. |
| NodePort Service | No ingress controller to install. | Ingress, LoadBalancer. | Not how you would expose a production app. |
| Fixed version tags | A tag always means one image, so a Git commit fully describes what runs. | `:latest`, image digests (even stricter). | You must choose a new tag for every release. |
| PowerShell scripts | Run natively on Windows with nothing to install. | Make, bash, Python scripts. | Windows-focused. |

---

## 5. The 50 questions

Each answer is short enough to say aloud. "In this project" lines point at the proof.

### 5.1 Beginner questions (1 to 20)

### Q1. What is GitOps?

GitOps is a way of running systems where Git holds the desired state as declarative files, and software in the environment keeps the real system equal to it. Changes are made by commits, not by running commands against the system. The OpenGitOps project names four principles: declarative, versioned and immutable, pulled automatically, and continuously reconciled.

**In this project:** GitHub holds the manifests, and Argo CD does the pulling and the reconciling.

### Q2. What problem does GitOps solve?

Changes made by hand or by a script leave no clear record, make rollback slow, and let the real system drift away from what anyone wrote down. A push pipeline also needs credentials to the cluster. With GitOps every change is a commit that shows who, what, when and why. A rollback is a revert. Drift is found and undone. The cluster pulls, so cluster credentials stay inside.

### Q3. What does "Git is the single source of truth" mean here?

If a fact about the running app, such as the image tag, the number of replicas or the banner text, is not in the `k8s/` folder on branch `main`, it is not supposed to exist in the cluster. When Git and the cluster disagree, Git wins: Argo CD changes the cluster, never the other way round.

**In this project:** Test 3 shows it. A change made by hand disappears.

### Q4. What is Argo CD, and what does it do in your project?

Argo CD is an open-source Kubernetes controller that implements GitOps. You describe an Application: which repository, branch and folder, and which cluster and namespace. Argo CD keeps the two equal. It is a CNCF graduated project.

**In this project:** One Application, `gitops-dashboard`, watches `k8s/` on `main` and deploys into `gitops-demo` with automated sync, prune and self-heal. Argo CD itself runs as seven pods in the `argocd` namespace and has a web page.

### Q5. What is Kubernetes, and why does this project need it?

Kubernetes runs containers on one or more machines and keeps them in the state you declare. It starts pods, restarts failed ones, replaces them during updates, and gives them stable network addresses. GitOps with Argo CD needs a declarative API to reconcile against, and Kubernetes is that API.

**In this project:** It provides the Deployment (replicas and rolling updates), the Service, the ConfigMap, the probes and the security settings.

### Q6. What is Minikube, and why not a cloud cluster?

Minikube runs a one-node Kubernetes cluster on a laptop. Here it runs as a container inside Docker Desktop. It is free and starts with one command. It offers the same Kubernetes API as a cloud cluster, so the manifests and the Argo CD setup carry over. A cloud cluster costs money and is not needed to show GitOps.

**Trade-off:** One node means no high availability. On Windows with the Docker driver, you reach a NodePort only through `minikube service --url`, and that window must stay open.

### Q7. What is the difference between a Docker image and a container?

An image is a read-only package made from a Dockerfile: the app, Python, the libraries and the settings. A container is a running instance of an image. One image can run as many containers.

**In this project:** Each pod runs one container from the image tag named in the Deployment, so two pods mean two containers from `gitops-dashboard:1.0.0`.

### Q8. Why did you push the image to Docker Hub?

A registry stores images so they can be pulled by name and tag. The cluster has to download the image from somewhere it can reach. A public Docker Hub repository needs no pull credentials. The tags there, `1.0.0` and `1.1.0`, are exactly what a rollback goes back to.

### Q9. What does your application do, and why this one?

The GitOps Dashboard is a small Flask app. It shows its version, the pods that answer requests (by name), the settings from the ConfigMap, and the Git commit it was built from. A change log records what happens while the tab is open: a new pod, a release complete, a theme change. I built it so every GitOps action is visible on a page, not only in a terminal.

### Q10. What are a Pod, a ReplicaSet and a Deployment?

A Pod is the smallest unit Kubernetes runs: one or more containers that share a network. Pods are disposable. A ReplicaSet keeps a set number of identical pods alive. A Deployment manages ReplicaSets and gives declarative updates: when the pod template changes, for example a new image tag, it creates a new ReplicaSet and moves the pods over gradually. The old ReplicaSet stays at zero pods as history.

**In this project:** Deployment `gitops-dashboard` with `replicas: 2`.

### Q11. What is a Service, and why NodePort?

A Service is one stable address and a load balancer in front of changing pods, chosen by label. Type NodePort also opens a port on the node, here 30080. I used NodePort because Minikube has no cloud load balancer and I did not want to install an ingress controller. In production I would use an Ingress or a LoadBalancer.

### Q12. What is a ConfigMap, and how does the app use it?

A ConfigMap stores non-secret settings as key and value pairs in the cluster. Mine has three keys: `environment`, `banner_message` and `theme`. It is mounted as files in `/etc/gitops-config`, and the app reads them on every request. So a changed ConfigMap changes the page without restarting any pod.

### Q13. What is a namespace, and which ones do you use?

A namespace is a named partition of the cluster. Objects in different namespaces do not collide, and permissions and policies can be set per namespace. I use `argocd` for Argo CD and `gitops-demo` for the app. The app namespace carries the label that enforces the `restricted` Pod Security level.

### Q14. What is a manifest, and what is YAML?

A manifest is a file that describes an object you want in the cluster: its kind, name and settings. YAML is the readable text format, based on indentation, that these files use. Manifests are declarative: they say what you want, not the steps to get it.

### Q15. What are labels and selectors?

Labels are `key: value` tags on objects. Selectors choose objects by their labels.

**In this project:** The pods carry `app.kubernetes.io/name: gitops-dashboard`. The Deployment's selector uses it to know which pods it owns. The Service's selector uses it to know where to send traffic. If the labels did not match, the Service would have nobody to send traffic to.

### Q16. What do Synced, OutOfSync, Healthy and Degraded mean?

Sync status compares Git with the cluster. `Synced` means equal. `OutOfSync` means they differ. `Unknown` means Argo CD cannot compare, for example because the repository is unreachable. Health status describes the running objects. `Healthy` means all is well, for a Deployment that all pods are ready. `Progressing` means not ready yet, for example during a rollout. `Degraded` means something failed. `Missing` means the object is in Git but not in the cluster.

### Q17. What is automated sync, and how long until a push reaches the cluster?

With `syncPolicy.automated`, Argo CD applies differences by itself, so nobody presses Sync. It checks Git every 120 seconds plus up to 60 seconds of random delay, so a push shows up within about three minutes. A refresh annotation, or a webhook, makes it immediate.

**In this project:** For demos I use `kubectl annotate application gitops-dashboard -n argocd argocd.argoproj.io/refresh=hard --overwrite`.

### Q18. What is self-healing? Give an example.

With `selfHeal: true`, Argo CD reverts changes made to the cluster outside Git. If I run `kubectl scale deployment gitops-dashboard --replicas=5`, Argo CD sees that the live Deployment differs from Git (`replicas: 2`) and scales it back. If I delete the Service, it creates it again. This is different from Kubernetes replacing a deleted pod (Test 3C).

### Q19. What does `prune` do?

With `prune: true`, an object that you remove from Git is also deleted from the cluster. Without it, the object stays and the Application shows `OutOfSync`.

**In this project:** Test 5 (optional): `git rm k8s/service.yaml`, push, and the Service is deleted. The risk is that a mistaken delete in Git deletes the object, so changes need review.

### Q20. Why fixed image tags and never `:latest`?

`latest` is a moving label. Two nodes could run different images under the same name, a rollback would have nothing to go back to, and Git would show no change when the image changed. A fixed tag such as `1.0.0` always means one image, so the commit that names the tag fully describes what runs. I never overwrite a tag after pushing it. An image digest is even stricter, because it cannot be moved at all.

### 5.2 Intermediate questions (21 to 38)

### Q21. What is the difference between push-based and pull-based deployment?

In push-based deployment a pipeline outside the cluster runs `kubectl apply` or `helm upgrade`. It needs credentials for the cluster, and nothing checks the cluster afterwards. In pull-based GitOps an agent inside the cluster fetches the desired state from Git and applies it. The credentials stay inside, the agent only needs to read Git, and because it keeps checking, drift is corrected. A pipeline still builds and tests the code. GitOps replaces only the deploy step.

### Q22. How does Argo CD notice a change in Git? What about webhooks?

By polling. The repo-server fetches the repository and renders the manifests, and the application controller compares them with the live objects. The default is every 120 seconds plus up to 60 seconds of jitter. A GitHub webhook to the Argo CD API makes it immediate, but Minikube on my PC has no public address for GitHub to call, so I use polling and the hard refresh annotation.

### Q23. Walk me through a release, from `git push` to the new version live.

1. I edit the code and commit it.
2. I build image `1.1.0` and push it to Docker Hub with the script.
3. I change the tag on the `image:` line in `k8s/deployment.yaml`, commit as `Deploy 1.1.0`, and push.
4. Argo CD fetches the commit and renders it. The controller sees that the Deployment differs from the live one, so the Application is `OutOfSync`.
5. Automated sync applies it. The pod template changed, so Kubernetes creates a new ReplicaSet.
6. The rolling update starts one new pod, waits for its readiness probe and 5 seconds more, removes one old pod, and repeats.
7. The kubelet pulls `1.1.0` from Docker Hub for each new pod.
8. The Application is `Synced` and `Healthy`, and the dashboard shows `1.1.0`.

### Q24. How does Argo CD know which objects belong to an Application?

It marks every object it creates with a tracking annotation, `argocd.argoproj.io/tracking-id`. Argo CD 3 uses the annotation by default. Older versions used a label. Argo CD only compares and prunes objects it tracks, and only the fields written in Git. Something extra that another tool adds, such as a label, is left alone.

### Q25. How is Argo CD's self-healing different from Kubernetes' own?

Kubernetes controllers restore the state of the objects that exist. If I delete a pod, the ReplicaSet creates another. But Kubernetes trusts whatever Deployment object currently exists. If someone edits the Deployment itself, Kubernetes obeys. Argo CD compares the objects with Git and reverts the objects.

**In this project:** Test 3C (delete a pod) is Kubernetes. Tests 3A and 3B (scale by hand, delete the Service) are Argo CD.

### Q26. How do you roll back? Why not the Rollback button?

I run `git revert` on the release commit and push. The new commit changes the tag back to `1.0.0`, and Argo CD rolls it out with the same rolling update. Argo CD's documentation says a rollback cannot be done on an Application with automated sync on, and the next sync would apply Git again anyway. So Git is where I control it. A revert keeps all history. `git reset` with a force push would rewrite shared history, which is unsafe.

### Q27. What is the difference between a readiness and a liveness probe?

Readiness asks "should this pod receive traffic?". If it fails, the pod is removed from the Service and not restarted. Liveness asks "is the container stuck?". If it keeps failing, the kubelet restarts the container.

**In this project:** Readiness calls `/readyz` (the page file can be read). Liveness calls `/healthz` (the process answers). `/healthz` is shallow on purpose. If it checked something outside the app, an outage of that thing would restart every pod at once.

### Q28. Explain `maxSurge: 1` and `maxUnavailable: 0`.

`maxSurge: 1` allows one pod more than `replicas` during an update, so up to three. `maxUnavailable: 0` means there are never fewer than two available pods. Together: start a new pod, wait until it is ready, remove one old pod, repeat. There is no downtime as long as readiness is honest. The cost is room for one extra pod.

### Q29. Why does the banner change without a restart? When would a restart be needed?

The ConfigMap is mounted as a volume, and the app rereads the files on every request. Kubernetes refreshes mounted ConfigMap files "eventually", so it takes a minute or more. A restart would be needed if the value were passed as an environment variable (not updated), mounted with `subPath` (not updated), or cached by the app at startup.

### Q30. Why `minReadySeconds`, `progressDeadlineSeconds` and a `preStop` hook?

`minReadySeconds: 5` means a new pod must stay ready for 5 seconds before it counts as available, which catches a pod that crashes right after it becomes ready. `progressDeadlineSeconds: 120` marks a stalled rollout as failed, so it shows `Degraded` instead of hanging silently. `preStop: sleep 5` gives the Service time to stop routing to a pod before the app starts shutting down. Together with gunicorn's 20-second graceful timeout it fits inside the 30-second grace period.

### Q31. What are the risks of `prune` and of the Application finalizer?

Prune deletes cluster objects when files disappear from Git, so a mistaken `git rm` deletes them. Argo CD will not prune an Application down to nothing unless `allowEmpty` is set. The finalizer `resources-finalizer.argocd.argoproj.io` makes deleting the Application also delete everything it deployed. That is good for clean-up and dangerous if done by accident. I would reduce the risk with pull request review, an AppProject that limits what an Application may touch, and the `Prune=false` sync option on objects that must never be deleted automatically.

### Q32. What does `retry` do?

My `retry` block (limit 3, wait 10 seconds, doubling, at most 2 minutes) makes Argo CD try a failed sync again. Without it, a failed automated sync is not retried for the same commit. You would have to push a new commit or sync by hand. Retry helps with short-lived failures, for example a registry that is briefly unreachable.

### Q33. What security measures did you apply?

- **Image:** multi-stage build on a slim base, pinned packages, no build tools in the final image, a non-root user with the numeric ID 10001.
- **Pod and container:** `runAsNonRoot`, no privilege escalation, all capabilities dropped, the default seccomp profile, a read-only root file system with a small `/tmp`, no service account token, and resource limits.
- **Namespace:** Pod Security Admission at `restricted`, which refuses weaker pods.
- **Repository:** public, so nothing secret in it, plus `.gitignore` and scans before pushing.
- **App:** restrictive response headers, and server text written only as plain text.
- **Argo CD:** the first-login secret is deleted after the password is changed.

Not covered: network policies, image scanning and signing, SSO and RBAC.

### Q34. Why a multi-stage Dockerfile? How does layer caching help?

Stage one builds a virtual environment with `pip install`. Stage two starts from a clean `python:3.13-slim` and copies only that environment and the app files. The final image has no pip cache or build leftovers, so it is smaller and has less to attack. Docker reuses a layer until its input changes, so I copy `requirements.txt` and install packages before copying the code. Editing code then does not download the packages again.

### Q35. Why is the Application file outside the `k8s/` folder?

Argo CD syncs the `k8s/` folder. If the Application file were inside, Argo CD would manage its own Application, which is circular and risky: a prune could delete it. So it lives in `argocd/` and I apply it once by hand. The scalable form of this is the app-of-apps pattern: one root Application, applied by hand, that points to a folder of Applications.

### Q36. Why a public repository? What changes for a private one?

A public repository needs no credentials in Argo CD, and mine holds nothing secret. For a private repository I would add it in Argo CD under Settings, Repositories, with a read-only deploy key or token. Argo CD stores it as a Kubernetes Secret in its own namespace, and it is never committed. I would also turn on branch protection and pull request reviews on the repository.

### Q37. How does traffic reach the pods? Why `keepalive = 0`?

The Service selects the ready pods by label, and kube-proxy spreads new connections over them. Gunicorn's `keepalive = 0` closes each connection after one response, so each poll from the page can land on a different pod. That is why the dashboard can show both pods. On Windows with the Docker driver the node's NodePort is not reachable from the host, so `minikube service --url` opens a local tunnel and its window must stay open. `kubectl port-forward` would pin the page to one pod, so I do not use it for the dashboard.

### Q38. How do you prove Argo CD deployed the commit you pushed?

I compare the revision Argo CD reports with my latest commit: `kubectl get application gitops-dashboard -n argocd -o jsonpath="{.status.sync.revision}"` must equal `git rev-parse HEAD`. The History and Rollback page lists each revision. The image records the commit it was built from, and the dashboard shows it under "This release".

### 5.3 Advanced questions (39 to 50)

### Q39. How would you handle secrets in a GitOps repository?

Never commit them in plain text. There are two families of solutions. Encrypt them so they are safe in Git: Sealed Secrets (a controller in the cluster holds the key and turns a `SealedSecret` into a `Secret`) or SOPS (values encrypted with age or a cloud KMS key). Or keep them out of Git and sync them from a secrets manager with the External Secrets Operator (Vault or a cloud secrets manager). Remember that a Kubernetes Secret is only base64-encoded unless encryption at rest is switched on, so RBAC matters too. My project has no secrets by design. Adding one of these is my first security step.

### Q40. How would you manage dev, staging and production?

One set of base manifests and an overlay per environment (Kustomize) or a values file per environment (Helm), in folders such as `envs/dev`, `envs/staging` and `envs/prod`. One Argo CD Application per environment, or an ApplicationSet that generates them, each pointing to its folder and its cluster. Promotion is a pull request that moves the image tag from one folder to the next. Folders are usually better than long-lived branches, because the differences stay visible and branches do not drift apart.

### Q41. How would you automate the image build and the tag update?

A CI pipeline, for example GitHub Actions, runs on every merge: tests, build, vulnerability scan, push with a unique tag (a version or the commit ID). Then it changes the tag in the GitOps repository by a bot commit or a pull request, with a tool such as `kustomize edit set image` or `yq`. Argo CD deploys that commit. Alternatives are Argo CD Image Updater, a separate project that watches the registry and writes back to Git, and Flux's image automation. I keep CI and CD separate: CI produces the artifact, and a Git commit triggers the deployment.

### Q42. What is app-of-apps, and what is an ApplicationSet?

App-of-apps is a root Application whose folder contains other Application manifests. One `kubectl apply` bootstraps the whole list, and it suits a hand-written list. An ApplicationSet is a controller that generates Applications from a template and a generator: a list, the folders or files in a Git repository, the clusters Argo CD knows, or pull requests. It suits many similar applications, clusters or environments. My install already runs the ApplicationSet controller, one of the seven pods, but I do not use it.

### Q43. What are sync waves and hooks?

A sync wave is an annotation, `argocd.argoproj.io/sync-wave`, that orders resources inside one sync. Lower waves go first, and Argo CD waits for a wave to be healthy before the next one starts. A typical order is namespace, then CRDs, then an operator, then the app. Hooks are resources, usually Jobs, that run at a phase of the sync: `PreSync`, `Sync`, `PostSync` or `SyncFail`. A database migration is a typical `PreSync` job, and a smoke test or a notification a `PostSync` job. Without waves Argo CD already orders by kind, which is why my Namespace is created before the ConfigMap and the Deployment.

### Q44. What happens if an HPA changes the replica count? How do you handle emergencies?

An HorizontalPodAutoscaler changes `spec.replicas`. Argo CD then sees drift from the `replicas: 2` in Git, and self-heal reverts it, so the two would fight. The fix is to leave `replicas` out of the manifest when the HPA owns it, or to add `ignoreDifferences` for `/spec/replicas` to the Application, with the `RespectIgnoreDifferences=true` sync option. The same idea applies to any field that another controller changes. For a real emergency I would switch self-heal off on the Application, fix the problem, put the same change into Git, and switch self-heal on again, so Git stays the truth.

### Q45. How would you secure Argo CD itself?

Argo CD has wide permissions in the cluster, so it is a target. I would use SSO (OIDC or Dex) and disable the local admin account, define RBAC policies, and use AppProjects to restrict which repositories, clusters, namespaces and resource kinds each team can deploy. I would serve the API over TLS behind an ingress with a valid certificate, limit network access with network policies, keep repository credentials as least-privilege Secrets, keep Argo CD up to date, and protect the Git repository with branch protection and required reviews.

### Q46. What if GitHub or Argo CD is unavailable?

Running workloads keep running. Kubernetes does not need Git or Argo CD at runtime. If GitHub is unreachable, Argo CD cannot see new commits, so releases and reverts wait. If Argo CD is down, there is no sync and no self-healing until it returns. Nothing breaks by itself. To reduce the risk I would run Argo CD in high-availability mode and mirror the repository. For disaster recovery, a new cluster plus a fresh Argo CD plus one Application file brings the state back from Git. Data in volumes needs its own backup.

### Q47. How would you do canary or blue-green releases?

The Deployment's rolling update is basic. For canary or blue-green I would use Argo Rollouts, which adds a `Rollout` resource in place of the Deployment. It shifts traffic in steps through an ingress or a service mesh, and it can promote or abort automatically from metrics analysis. It works with Argo CD, which shows the Rollout's health. I would add it after monitoring exists, because the analysis needs metrics. The `/metrics` endpoint of the app is a start.

### Q48. Argo CD, Flux or Jenkins: how do you choose?

Jenkins and GitHub Actions are CI and push tools. They can deploy, but they do not keep reconciling the cluster afterwards. Argo CD and Flux are both CNCF graduated GitOps controllers. Argo CD has the Application model, a rich web page with diff and history, ApplicationSets, and management of many clusters from one place. Flux is a set of small controllers configured through its own resources, driven by the CLI, with image automation built in, and without a full web page by default. I chose Argo CD because its page makes sync, health and diff visible to a learner and because it is widely used. Flux would also meet the requirements.

### Q49. How would you scale Argo CD to hundreds of applications or clusters?

Measure first, then adjust. Run more application-controller replicas and shard the clusters between them. Scale the repo-server and tune caching. In a monorepo, use the `argocd.argoproj.io/manifest-generate-paths` annotation so that only commits that touch an Application's paths trigger manifest generation. Use webhooks instead of polling. Exclude noisy resource kinds that Argo CD does not need to watch. If needed, split into several Argo CD instances per team or environment.

### Q50. What would you improve first, and why?

In order of risk reduced per effort:

1. A **CI pipeline** that tests, scans, builds, pushes, and opens a pull request for the tag change. The manual image build is the weakest link, and the pipeline adds a quality gate.
2. **Environments** with Kustomize overlays and an ApplicationSet, promoted by pull request.
3. **Secret management** with External Secrets or Sealed Secrets.
4. **Ingress with TLS** and a webhook for instant sync, on a cluster GitHub can reach.
5. **Monitoring** with Prometheus and Grafana using `/metrics`, and notifications from Argo CD.
6. **Hardening:** network policies, image signing, SSO and RBAC.

---

## 6. Real-world applications

These are the situations where this pattern is used. Describe them in general terms, and do not claim experience you do not have.

| Situation | How GitOps with Argo CD helps |
|---|---|
| Platform teams | Developers change a repository through pull requests. They do not need direct access to the cluster. The platform team controls what may be deployed. |
| Many clusters and environments | One Git repository describes all of them. ApplicationSets stamp out an Application per environment or cluster. |
| Regulated industries | Every change is a reviewed commit with an author and a time. That is the audit trail for change management. |
| Disaster recovery | A lost cluster is rebuilt from Git: install Argo CD, apply one Application, and the state returns. Data still needs backups. |
| Edge and branch locations | Many small clusters each pull their own configuration, so nothing has to reach into them. |
| Safe releases | Rollback is a revert. With Argo Rollouts, canary and blue-green releases are added. |
| Onboarding and learning | New engineers read the repository to learn what is deployed. |

---

## 7. Limitations

State them yourself before the interviewer does. It shows that you understand your own work.

| Limitation | Why it matters | What you would do |
|---|---|---|
| One local Minikube node | No high availability, no real network or storage | Use a multi-node or cloud cluster |
| Argo CD polls about every 3 minutes | A visible delay | Add a webhook on a reachable cluster. Use a hard refresh in demos |
| The image is built by a script, by hand | A manual step, no tests or scan gate | Add a CI pipeline |
| One environment | No promotion path | Kustomize overlays and an ApplicationSet |
| No secrets handling | The project avoids secrets, so it does not show how to manage them | External Secrets or Sealed Secrets |
| Public repository and public image | Not suitable for private code | Private repository with credentials in Argo CD, and a private registry |
| Argo CD uses the built-in admin account, no SSO or RBAC | Fine for a laptop, not for a team | SSO, RBAC and AppProjects |
| NodePort and a tunnel window | Not how an app is exposed in production | Ingress with TLS |
| No monitoring or alerting | You see problems only when you look | Prometheus, Grafana and Argo CD notifications |
| Security covers the pod and the namespace | No network policies, image scanning or signing | Add them |
| Anonymous image pulls are rate limited by Docker Hub | Pulls can fail on a busy network | Authenticate pulls, or use another registry |

---

## 8. Future enhancements

| Enhancement | What it adds | First step |
|---|---|---|
| CI pipeline (GitHub Actions) | Tests, build, scan and push on every merge, then a pull request that changes the tag | A workflow that builds and pushes the image on a Git tag |
| Kustomize overlays and an ApplicationSet | Dev, staging and production from one base | Move `k8s/` into `base/` and add one overlay |
| Secret management | Safe handling of passwords and tokens | Install External Secrets or Sealed Secrets |
| Ingress with TLS and a webhook | A real address, HTTPS and instant sync | Ingress controller and cert-manager |
| Argo Rollouts | Canary and blue-green releases with automatic analysis | Convert the Deployment to a Rollout |
| Prometheus and Grafana | Dashboards and alerts from `/metrics` | Scrape the existing endpoint |
| Argo CD notifications | A message when a sync succeeds or fails | Configure the notifications controller that is already installed |
| SSO, RBAC and AppProjects | Safe use by a team | Create a project that limits repositories and namespaces |
| Network policies | Only the traffic that is needed | Default deny, then allow the Service |
| Image scanning and signing | Know what is in the image and who built it | Scan in CI, sign with cosign |
| Horizontal Pod Autoscaler | Replicas follow load | Add an HPA, and `ignoreDifferences` for replicas |
| Policy as code | Reject bad manifests before they run | Kyverno or OPA Gatekeeper |

---

## 9. Facts to have ready

| Topic | Fact |
|---|---|
| Repository | `gitops-argocd-k8s`, public, branch `main` |
| Argo CD | v3.6.1, seven pods in the `argocd` namespace |
| App | Python 3.13, Flask 3.1.3, gunicorn 27.0.1 |
| Image | `YOUR_DOCKERHUB_USERNAME/gitops-dashboard`, tags `1.0.0` and `1.1.0`, never `:latest` |
| Namespaces | `argocd` and `gitops-demo` |
| Application | `gitops-dashboard`, path `k8s`, branch `main`, automated sync with prune and self-heal, retry limit 3 |
| Deployment | 2 replicas, `RollingUpdate` with `maxSurge: 1` and `maxUnavailable: 0`, `minReadySeconds: 5`, `progressDeadlineSeconds: 120` |
| Probes | Readiness `/readyz` every 5 s, liveness `/healthz` every 10 s |
| Resources | Requests 50m CPU and 64Mi memory. Limits 250m CPU and 192Mi memory. QoS class `Burstable`. |
| Security | UID 10001, non-root, read-only root file system, all capabilities dropped, seccomp `RuntimeDefault`, no service account token, Pod Security `restricted` |
| Ports | 8080 in the container, 80 on the Service, NodePort 30080, 8443 for the Argo CD tunnel |
| ConfigMap | `gitops-dashboard-config`, keys `environment`, `banner_message`, `theme`, mounted at `/etc/gitops-config` |
| Git polling | Every 120 s plus up to 60 s jitter, about 3 minutes |
| Hard refresh | `kubectl annotate application gitops-dashboard -n argocd argocd.argoproj.io/refresh=hard --overwrite` |
| Rollback | `git revert COMMIT_ID` and push. The Rollback button is not available with automated sync. |
| Tests | 1 initial deploy, 2A config change, 2B new version, 3 self-healing, 4 version management, 5 prune (optional) |
| Who heals | Kubernetes replaces missing pods. Argo CD reverts objects that differ from Git. |
