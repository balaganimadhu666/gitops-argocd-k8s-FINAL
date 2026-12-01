# 2. Install the tools on Windows

**Terminal:** Windows PowerShell (a normal window, not "Run as administrator", unless a step says so). Open it from the Start menu: type `Terminal` or `PowerShell`.
**Time:** about 60 minutes. Most of it is downloading.

## 2.1 What you need

| Need | Why |
|---|---|
| Windows 10 (22H2) or Windows 11, 64-bit | Docker Desktop needs a current Windows build. See Docker's page for the exact numbers. |
| About 8 GB of RAM and 20 GB of free disk | Docker, Minikube and Argo CD run together on your PC. Minikube's own minimum is 2 CPUs, 2 GB of free memory and 20 GB of disk. |
| CPU virtualization turned on | Docker Desktop runs Linux inside a small virtual machine. |
| An internet connection | Every tool downloads images and packages. |

**Check virtualization.** Open Task Manager (Ctrl+Shift+Esc), choose **Performance**, then **CPU**. The line **Virtualization** must say `Enabled`. If it says `Disabled`, turn on Intel VT-x or AMD-V (also called SVM) in your PC's BIOS or UEFI settings. How you open them depends on the maker of your PC.

**Tool names.** `winget` is Windows' built-in installer. It is on Windows 11 and on current Windows 10. If you type `winget` and PowerShell does not know it, install the App Installer from the Microsoft Store, or use the download links below instead. The first time, `winget` may ask you to accept its source terms. Type `Y` and press Enter.

**After every install, open a new PowerShell window.** An old window does not see the new tool.

## 2.2 Install order

| Step | Tool | Used for |
|---|---|---|
| 2.3 | Git | Version control, push to GitHub |
| 2.4 | Python | Run the app and its tests on your PC |
| 2.5 | VS Code (optional) | Edit files |
| 2.6 | Docker Desktop | Build and run container images |
| 2.7 | kubectl | Talk to Kubernetes |
| 2.8 | Minikube | A Kubernetes cluster on your PC |
| 2.9 | Start the cluster | |

## 2.3 Git

- **Official page:** https://git-scm.com/install/windows
- **With winget:**

  ```powershell
  winget install --id Git.Git -e --source winget
  ```

- **Check** (in a new window):

  ```powershell
  git --version
  ```

  You should see `git version` followed by a number and `windows`.

Git for Windows includes Git Credential Manager. It signs you in to GitHub through the browser, so you never type a token into a file ([guide 4](04-github.md)).

## 2.4 Python

- **Official page:** https://www.python.org/downloads/windows/
- Download the installer for a Python 3.13 release. **Tick "Add python.exe to PATH"** on the first screen, then choose **Install Now**.
- **Or with winget:**

  ```powershell
  winget install Python.Python.3.13
  ```

- **Check:**

  ```powershell
  python --version
  ```

  You should see `Python 3.13` and a patch number. Any version from 3.10 up works for this project. The Docker image uses 3.13.

If `python` opens the Microsoft Store instead, open **Settings, Apps, Advanced app settings, App execution aliases** and turn off the two `python` entries. Or use `py --version` and write `py` where this project says `python`.

## 2.5 VS Code (optional)

- **Official page:** https://code.visualstudio.com/
- **With winget:** `winget install Microsoft.VisualStudioCode`
- **Check:** `code --version`

Any text editor works. VS Code is recommended because it saves files as plain UTF-8, which is what YAML needs.

## 2.6 Docker Desktop

- **Official page and requirements:** https://docs.docker.com/desktop/setup/install/windows-install/
- Docker Desktop is free for personal use and education. Check Docker's terms if you use it at work.

1. Download **Docker Desktop for Windows** from that page and double-click `Docker Desktop Installer.exe`.
2. On the Configuration screen, choose **Use WSL 2 instead of Hyper-V**. This is the recommended setting.
3. Finish the installer and restart Windows if it asks.
4. **Start Docker Desktop yourself.** It does not start automatically after the first install. Search for `Docker Desktop` in the Start menu, open it, and accept the terms.
5. Wait until the whale icon in the tray stops moving and the app says the engine is running. The first start takes a few minutes.

**Check:**

```powershell
docker --version
docker run --rm hello-world
```

The second command downloads a tiny test image. You should see a message that starts with `Hello from Docker!`. This proves that Docker can pull images and run containers.

**Check WSL** (Docker's page asks for a recent WSL):

```powershell
wsl --version
```

If it prints nothing useful, update WSL: `wsl --update`.

## 2.7 kubectl

- **Official page:** https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/
- **With winget:**

  ```powershell
  winget install -e --id Kubernetes.kubectl
  ```

- **Check:**

  ```powershell
  kubectl version --client
  ```

  You should see a `Client Version` line. It is normal that it cannot reach a server yet.

## 2.8 Minikube

- **Official page:** https://minikube.sigs.k8s.io/docs/start/
- **With winget:**

  ```powershell
  winget install Kubernetes.minikube
  ```

- **Check** (in a new window):

  ```powershell
  minikube version
  ```

## 2.9 Start the cluster

Make sure Docker Desktop is running, then:

```powershell
minikube start --driver=docker --cpus=2 --memory=3072
```

| Part | Meaning |
|---|---|
| `--driver=docker` | Run the cluster as a container inside Docker Desktop. |
| `--cpus=2` | Give the cluster 2 CPU cores. |
| `--memory=3072` | Give it 3 GB of memory. Argo CD plus the app fit in this. If your PC has 16 GB or more, `--memory=4096` is more comfortable. |

The first start downloads a lot and can take 3 to 10 minutes. At the end you should see that `kubectl` is configured to use the `minikube` cluster.

Make Docker the default so you can type a shorter command next time:

```powershell
minikube config set driver docker
```

**Check:**

```powershell
minikube status
kubectl get nodes
kubectl get pods -A
```

You should see:
- `host: Running`, `kubelet: Running`, `apiserver: Running` and `kubeconfig: Configured`.
- One node named `minikube` with status `Ready`.
- Pods in `kube-system`, all `Running` (after a minute).

## 2.10 Check everything at once

```powershell
git --version
python --version
docker --version
kubectl version --client
minikube version
kubectl config current-context
```

The last line must print `minikube`. If it prints something else, kubectl points at a different cluster. Fix it with `kubectl config use-context minikube`.

## 2.11 Your daily routine

After you restart your PC:

1. Start **Docker Desktop** and wait until it is running.
2. Run `minikube start`. Argo CD and the app start again by themselves.
3. Run `kubectl get pods -A` and wait until the pods are `Running`.

When you finish for the day, `minikube stop` frees the memory. Your cluster and its data stay.

## 2.12 Common errors

| What you see | Cause | Fix |
|---|---|---|
| Docker Desktop says WSL 2 is missing or incomplete, or a virtualization message | WSL is not installed or is old, or virtualization is off | In an administrator PowerShell run `wsl --install`, then `wsl --update`, and restart. Turn on virtualization in the BIOS (see 2.1). |
| Docker Desktop stays on "Starting" | The WSL engine is stuck | Run `wsl --shutdown`, then start Docker Desktop again. Restart Windows if it repeats. |
| `docker` says it cannot connect to the engine, or mentions a pipe | Docker Desktop is not running | Start Docker Desktop and wait for the engine. |
| `minikube start` fails and mentions `PROVIDER_DOCKER_NOT_RUNNING` | Docker Desktop is not running | Start Docker Desktop, then run `minikube start` again. |
| `minikube start` complains that the requested memory is more than Docker has | Docker Desktop has less memory than you asked for | Use less, for example `--memory=2500`. Or give WSL more: create the file `C:\Users\YOUR_NAME\.wslconfig` with the two lines `[wsl2]` and `memory=6GB`, run `wsl --shutdown`, and start Docker Desktop again. See https://learn.microsoft.com/en-us/windows/wsl/wsl-config |
| `kubectl`, `minikube` or `git` is "not recognized" | The window was opened before the install | Close the window and open a new one. If it still fails, restart Windows. |
| Downloads fail or time out, images do not pull | A VPN or a company proxy is in the way | Turn the VPN off while you run `minikube start`. |
| PowerShell says "running scripts is disabled on this system" | Windows blocks scripts by default | Run the script this way: `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\NAME.ps1`. It changes nothing permanent. |
| `minikube start` hangs for a long time on the first run | It is downloading the base image | Wait. If it runs longer than 15 minutes, press Ctrl+C, run `minikube delete`, and start again. |

If you meet an error that is not in this table, copy the whole message. Searching for its first line usually finds the answer.

Next: [3. The app and the Docker image](03-app-and-docker.md).
