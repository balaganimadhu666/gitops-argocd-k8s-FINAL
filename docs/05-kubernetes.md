# 5. The Kubernetes manifests

**Terminal:** Windows PowerShell. **Folder:** the project folder (`cd $HOME\projects\gitops-argocd-k8s`).
**Time:** about 30 minutes to read. The optional hands-on step in 5.7 adds 10 minutes.

A **manifest** is a YAML file that describes an object you want in the cluster. You write what you want, and Kubernetes works to make it true. This is the same idea as GitOps, one level lower: Kubernetes keeps the cluster equal to the manifests, and Argo CD keeps the manifests equal to Git.

The four manifests of this project are in the folder [k8s](../k8s). The Argo CD Application file is in [argocd](../argocd) and has its own guide ([6](06-argocd.md)).

## 5.1 The objects, in plain words

| Object | What it is |
|---|---|
| Namespace | A named room in the cluster. Objects in different namespaces do not get in each other's way. |
| ConfigMap | A bundle of settings kept outside the image, so you can change them without building a new image. |
| Pod | One or more containers that run together. The smallest thing Kubernetes runs. Pods are disposable. |
| ReplicaSet | Keeps a set number of identical Pods alive. You rarely write one yourself. |
| Deployment | Manages ReplicaSets. It starts Pods, keeps the number right, and replaces Pods step by step when you change the template. |
| Service | One stable address and name in front of changing Pods. It spreads traffic over the Pods that are ready. |
| Label | A `key: value` tag on an object. Other objects find it by its labels. |
| Probe | A check that Kubernetes runs against a container to learn whether it is alive or ready. |

## 5.2 How the four files fit together

```
namespace.yaml   creates the room "gitops-demo"
configmap.yaml   three settings, mounted into the Pods as files
deployment.yaml  2 Pods; each runs the image and mounts the ConfigMap
service.yaml     one address that sends traffic to the Pods
```

One label links them: `app.kubernetes.io/name: gitops-dashboard`. The Deployment's `selector` says "I own the Pods that carry this label". The Pod template gives every Pod this label. The Service's `selector` says "send traffic to the Pods that carry this label". If the label differs in one place, the link breaks: the Deployment cannot find its Pods, or the Service has nobody to send traffic to.

## 5.3 namespace.yaml

| Line | What it means |
|---|---|
| `apiVersion: v1` | Namespaces belong to Kubernetes' core API. |
| `kind: Namespace` | The type of object. |
| `name: gitops-demo` | The name of the room. Every other file in `k8s/` puts its objects here. |
| `app.kubernetes.io/part-of: gitops-argocd-demo` | A label that marks every object of this project as one system. |
| `pod-security.kubernetes.io/enforce: restricted` | Turns on Pod Security Admission for this namespace at the `restricted` level (see below). |

**Pod Security Admission.** Kubernetes has three Pod Security levels: `privileged`, `baseline` and `restricted`. With `enforce: restricted`, Kubernetes checks every new Pod in this namespace against the strictest level and refuses a Pod that breaks a rule. The error contains `violates PodSecurity`. The Deployment follows the rules like this:

| Rule of `restricted` | Where the Deployment meets it |
|---|---|
| Containers must not run as root | `runAsNonRoot: true` and `runAsUser: 10001` |
| No privilege escalation | `allowPrivilegeEscalation: false` |
| Drop all Linux capabilities | `drop:` with `- ALL` |
| A seccomp profile must be set | `type: RuntimeDefault` |
| Only safe volume types | Only `configMap` and `emptyDir` are used |

Kubernetes' pages on this: https://kubernetes.io/docs/concepts/security/pod-security-admission/ and https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/

Argo CD creates this namespace from the file and applies a Namespace before the objects that live in it.

## 5.4 configmap.yaml

| Line | What it means |
|---|---|
| `apiVersion: v1` | ConfigMaps belong to the core API. |
| `kind: ConfigMap` | The type of object. |
| `name: gitops-dashboard-config` | The name the Deployment uses to mount it. |
| `namespace: gitops-demo` | Where it lives. A Pod can only use ConfigMaps from its own namespace. |
| `data:` | The settings, written as `key: value` pairs. |
| `environment: "minikube"` | The short name in the page header. Up to 40 characters. |
| `banner_message: "This text lives in k8s/configmap.yaml. Argo CD deployed it from Git."` | The text of the banner. Up to 200 characters. |
| `theme: "indigo"` | The colour theme: `indigo`, `emerald`, `amber`, `rose` or `slate`. Anything else falls back to `indigo`. |

**How the app sees it.** Each key becomes one file in `/etc/gitops-config` inside the Pod: `environment`, `banner_message` and `theme`. The app reads these files again on every request. When the ConfigMap changes and Kubernetes refreshes the files, the page changes **without restarting any Pod**.

**What Kubernetes says about ConfigMap updates:**

| How a ConfigMap is used | Does it update in a running Pod? |
|---|---|
| Mounted as a volume (this project) | Yes, "eventually". The kubelet refreshes the files on its own schedule. There is no fixed time, so allow a minute or more. |
| Passed as environment variables | No. Only a restart of the Pod picks up new values. |
| Mounted with `subPath` | No. |

A ConfigMap can hold at most 1 MiB. It is not for secrets: it is not encrypted and not hidden. Kubernetes' page: https://kubernetes.io/docs/concepts/configuration/configmap/

## 5.5 deployment.yaml

Open [k8s/deployment.yaml](../k8s/deployment.yaml) next to this guide. The tables follow the file from top to bottom.

### The top of the file

| Line | What it means |
|---|---|
| `apiVersion: apps/v1` | Deployments belong to the `apps` API group, version `v1`. |
| `kind: Deployment` | An object that keeps a set of identical Pods running and replaces them in a controlled way. |
| `name: gitops-dashboard` | The name of the Deployment. Its Pods get names that start with it. |
| `namespace: gitops-demo` | The namespace that holds it. Writing it in the file means `kubectl apply` and Argo CD put it in the right place. |
| `app.kubernetes.io/name: gitops-dashboard` | The standard label for the application name. The Service and the Deployment find Pods by it. |
| `app.kubernetes.io/component: web` | The standard label for the role of this part. |
| `app.kubernetes.io/part-of: gitops-argocd-demo` | The standard label for the bigger system. |

### How many Pods, and how they are replaced

| Line | What it means |
|---|---|
| `replicas: 2` | Keep 2 Pods running. If one disappears, Kubernetes starts another. Two Pods mean a crash or a rollout never leaves you with zero. |
| `revisionHistoryLimit: 5` | Keep the 5 most recent old ReplicaSets (one per earlier version). `kubectl rollout history` shows them. Argo CD's rollback in this project uses Git, not these. |
| `minReadySeconds: 5` | A new Pod must stay ready for 5 seconds before it counts as available. This slows a bad release down so the rollout can stop before it replaces the good Pods. |
| `progressDeadlineSeconds: 120` | If a rollout makes no progress for 120 seconds, Kubernetes marks it failed and Argo CD shows `Degraded`. Kubernetes does not undo it for you. |
| `type: RollingUpdate` | Replace Pods gradually. The other type, `Recreate`, stops all old Pods first. |
| `maxSurge: 1` | During an update there may be 1 Pod more than `replicas`, so up to 3. |
| `maxUnavailable: 0` | There are never fewer than 2 available Pods during an update. |
| `matchLabels:` | The Pods this Deployment owns are those with the label below it. It must match the labels in the Pod template, and it cannot be changed after creation. |
| `template:` | The recipe for each Pod. Everything below belongs to the Pod. Changing anything in the template, such as the image tag, starts a rollout. Changing `replicas` does not. |

**What happens when you change the image tag:**

1. Argo CD applies the new Deployment. Kubernetes creates a new ReplicaSet for the new template.
2. It starts 1 new Pod. For a while there are 3 Pods (`maxSurge: 1`).
3. The new Pod must pass its readiness probe and then stay ready for 5 seconds (`minReadySeconds`).
4. Kubernetes stops 1 old Pod. Now there are 2 Pods: one new, one old.
5. The same happens for the second old Pod.
6. The old ReplicaSet stays at 0 Pods as history.

At every moment at least 2 Pods are available, so the page never goes dark. Expect roughly half a minute to a minute once the new image is on the node. The first download of a new image adds time.

### The Pod

| Line | What it means |
|---|---|
| `automountServiceAccountToken: false` | Do not put a Kubernetes API token inside the Pod. The app never calls the Kubernetes API, so an attacker who gets into the Pod finds no token to steal. |
| `terminationGracePeriodSeconds: 30` | How long Kubernetes waits for a Pod to stop before it kills it. It includes the 5-second wait described under `preStop` below. |
| `runAsNonRoot: true` | Kubernetes refuses to start a container that would run as root (user number 0). |
| `runAsUser: 10001` | Run as user number 10001, the `app` user that the Dockerfile creates. It is a number because `runAsNonRoot` can only be checked against a number. |
| `runAsGroup: 10001` | Run with group number 10001. |
| `type: RuntimeDefault` | Use the container runtime's default seccomp profile. It blocks system calls that normal programs never need. |

### The container

| Line | What it means |
|---|---|
| `- name: dashboard` | The name of the container inside the Pod. |
| `image: YOUR_DOCKERHUB_USERNAME/gitops-dashboard:1.0.0` | Which image to run: Docker Hub user, repository, then the tag. **This is the line you change to release a new version.** |
| `imagePullPolicy: IfNotPresent` | Download the image only if the node does not have this tag yet. This is safe because a tag never changes ([guide 3](03-app-and-docker.md), section 3.5). |
| `- name: http` | A name for the port. The Service and the probes use the name, so the number appears only once. |
| `containerPort: 8080` | The port the app listens on. |
| `protocol: TCP` | The protocol of that port. |
| `fieldPath: metadata.name` | The Downward API: Kubernetes puts the Pod's own name into the variable `POD_NAME`, so the page can show which Pod answered. |
| `fieldPath: metadata.namespace` | The same for the namespace, in `POD_NAMESPACE`. |
| `fieldPath: status.podIP` | The Pod's IP address, in `POD_IP`. |
| `fieldPath: spec.nodeName` | The node the Pod runs on, in `NODE_NAME`. |

### Probes

| Line | What it means |
|---|---|
| `readinessProbe:` | "Is this Pod ready for traffic?" While it fails, the Pod keeps running but the Service sends it nothing. A rollout waits for it. |
| `path: /readyz` | The address Kubernetes calls. An answer from 200 to 399 counts as success. |
| `port: http` | The container port named `http`. |
| `initialDelaySeconds: 2` | Wait 2 seconds after the container starts before the first check. |
| `periodSeconds: 5` | Check every 5 seconds. |
| `timeoutSeconds: 2` | An answer slower than 2 seconds counts as a failure. |
| `failureThreshold: 3` | Three failures in a row make the Pod not ready. |
| `livenessProbe:` | "Is this container still alive?" When it keeps failing, Kubernetes **restarts** the container. |
| `path: /healthz` | The liveness address. It checks only that the process answers, so a slow dependency never causes a restart. |
| `initialDelaySeconds: 10` | The first liveness check comes 10 seconds after start, so a slow start is not killed. |
| `periodSeconds: 10` | Check every 10 seconds. |

### Resources

| Line | What it means |
|---|---|
| `cpu: 50m` | A **request**: the Pod reserves 50 millicores, one twentieth of a CPU core. The scheduler uses requests to choose a node. |
| `memory: 64Mi` | A request of 64 mebibytes of memory. |
| `cpu: 250m` | A **limit**: above 250 millicores the container is slowed down (throttled). |
| `memory: 192Mi` | A limit: above 192 MiB the container is killed (`OOMKilled`) and restarted. |

Requests and limits differ, so Kubernetes gives these Pods the quality-of-service class `Burstable`. `kubectl describe pod` shows it as `QoS Class`.

### Container security

| Line | What it means |
|---|---|
| `allowPrivilegeEscalation: false` | A process cannot gain more rights than the one that started it. |
| `readOnlyRootFilesystem: true` | The container cannot write to its own file system, so an attacker cannot plant files. The app writes only to `/tmp` and to memory. |
| `- ALL` | Under `capabilities: drop:`. Linux capabilities are slices of root's power. This removes all of them. |

### Stopping cleanly

| Line | What it means |
|---|---|
| `command: ["sleep", "5"]` | A `preStop` hook. When a Pod is asked to stop, Kubernetes starts removing it from the Service at the same time. This 5-second wait gives that removal time to finish, so no request reaches a Pod that is shutting down. Then the app gets the stop signal and finishes its open requests (gunicorn allows 20 seconds). 5 + 20 is less than the 30 seconds of `terminationGracePeriodSeconds`. |

### Volumes

| Line | What it means |
|---|---|
| `mountPath: /etc/gitops-config` | The folder where the ConfigMap appears inside the container, as the files `environment`, `banner_message` and `theme`. |
| `readOnly: true` | The container cannot change those files. |
| `mountPath: /tmp` | A writable scratch folder, needed because the root file system is read-only. |
| `- name: app-config` | The name of the first volume. It links the `volumeMounts` entry to the `volumes` entry. |
| `name: gitops-dashboard-config` | Which ConfigMap to mount. It must equal the name in `configmap.yaml`. |
| `- name: tmp` | The name of the second volume. |
| `emptyDir:` | An empty folder that lives as long as the Pod. |
| `sizeLimit: 16Mi` | At most 16 MiB. A Pod that writes more is evicted. |

## 5.6 service.yaml

| Line | What it means |
|---|---|
| `apiVersion: v1` | Services belong to the core API. |
| `kind: Service` | A stable address and load balancer in front of Pods. Pods come and go and change IP addresses. The Service keeps one name and one address. |
| `type: NodePort` | Also open a port on every node, so the app can be reached from outside the cluster. The default type, `ClusterIP`, is reachable only from inside. |
| `selector:` | Send traffic to every **ready** Pod that carries the label below it: `app.kubernetes.io/name: gitops-dashboard`. |
| `- name: http` | The name of the port. |
| `protocol: TCP` | The protocol. |
| `port: 80` | The port of the Service itself, inside the cluster. |
| `targetPort: http` | The container port named `http`, which is 8080. Using the name means the number is written only in the Deployment. |
| `nodePort: 30080` | The port opened on the node. It must be between 30000 and 32767. Fixing it keeps the guides stable. |

The Service spreads **new connections** over the ready Pods. The app closes each connection after one answer, so the dashboard can show several Pods answering in turn.

**Reaching it from Windows.** Minikube with the Docker driver runs the node inside Docker, so port 30080 is not open on your PC. Use `minikube service gitops-dashboard -n gitops-demo --url` and keep that window open ([guide 7](07-gitops-tests.md)).

## 5.7 Optional: try the manifests by hand first

Argo CD will do all of this for you in Test 1. Doing it once by hand shows what Argo CD automates, and it separates "my manifest is wrong" from "Argo CD is set up wrong". **Needs:** Minikube running, your names set ([guide 4](04-github.md), section 4.4) and image `1.0.0` on Docker Hub (section 4.8).

```powershell
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get all,configmap -n gitops-demo
```

The namespace is applied first on purpose. Files in a folder are applied in alphabetical order, so `configmap.yaml` would otherwise come before the namespace exists.

You should see `created` lines for the namespace, ConfigMap, Deployment and Service. After 10 to 60 seconds (the image has to download), `get all` lists 2 Pods with `READY 1/1` and `STATUS Running`, a Service of type `NodePort` with `80:30080/TCP`, and a Deployment with `READY 2/2`.

```powershell
kubectl rollout status deployment/gitops-dashboard -n gitops-demo
kubectl exec -n gitops-demo deploy/gitops-dashboard -- cat /etc/gitops-config/theme
minikube service gitops-dashboard -n gitops-demo --url
```

The second command prints the theme (`indigo`) read from the file inside the Pod, which shows that a ConfigMap key is a file. The third prints an address such as `http://127.0.0.1:PORT`. Keep its window open and open the address in your browser. Stop it with Ctrl+C when you are done.

**Then delete everything**, so Test 1 starts from an empty cluster and the first screenshot shows Argo CD doing the work:

```powershell
kubectl delete namespace gitops-demo
kubectl get namespace gitops-demo
```

The second command prints `Error from server (NotFound)` once the namespace is gone. That can take up to a minute. Wait for it.

## 5.8 Handy kubectl commands

| Goal | Command |
|---|---|
| Pods with their node and IP | `kubectl get pods -n gitops-demo -o wide` |
| Everything in the namespace | `kubectl get all,configmap -n gitops-demo` |
| Pods with their labels | `kubectl get pods -n gitops-demo --show-labels` |
| Which Pods the Service sends traffic to | `kubectl get endpointslices -n gitops-demo -l kubernetes.io/service-name=gitops-dashboard` |
| Why a Pod does not start | `kubectl describe pod POD_NAME -n gitops-demo` (read the Events at the bottom) |
| The app's log | `kubectl logs -n gitops-demo -l app.kubernetes.io/name=gitops-dashboard --tail=20` |
| Recent events | `kubectl get events -n gitops-demo --sort-by=.lastTimestamp` |
| State of a rollout | `kubectl rollout status deployment/gitops-dashboard -n gitops-demo` |
| Old versions Kubernetes kept | `kubectl rollout history deployment/gitops-dashboard -n gitops-demo` |
| The image the Deployment wants | `kubectl get deployment gitops-dashboard -n gitops-demo -o jsonpath="{.spec.template.spec.containers[0].image}"` |
| The ConfigMap files inside a Pod | `kubectl exec -n gitops-demo deploy/gitops-dashboard -- cat /etc/gitops-config/theme` |

## 5.9 Check your work

| Check | You should be able to answer |
|---|---|
| Which line starts a rollout? | The `image:` line in the Pod template. |
| Why can the banner change without a restart? | The ConfigMap is mounted as files, and the app reads them on every request. |
| Why does a rollout never leave zero Pods? | `maxUnavailable: 0` with `maxSurge: 1`. |
| Which label links Service and Pods? | `app.kubernetes.io/name: gitops-dashboard`. |
| What would Kubernetes do if you removed `runAsNonRoot`? | Refuse the Pod: the namespace enforces `restricted`. |

Next: [6. Install and configure Argo CD](06-argocd.md).
