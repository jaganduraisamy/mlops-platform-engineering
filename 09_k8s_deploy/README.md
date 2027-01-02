# 09: Deploy on Kubernetes

Until now you started the API with `uvicorn` or `docker run`. If that process dies, nobody notices. If traffic triples, nobody adds a copy. Kubernetes is a program that watches what you **declared** ("two copies of this container, ready when `/health` answers") and keeps making reality match it. This stage puts the stage 04 API and an MLflow server on a small local cluster.

## From Docker to Kubernetes

| You know | In Kubernetes | What it adds |
|---|---|---|
| a container | a **Pod** (one or more containers that live and die together) | a name, a place on a machine |
| `docker run` | a **Deployment** ("keep N pods of this image running") | replacement of dead pods, rolling updates, rollback |
| `-p 8000:8000` | a **Service** (a stable name and address in front of many pods) | load balancing; pods can come and go behind it |
| a disk volume | a **PersistentVolumeClaim** | a disk that outlives the pod |
| nothing | a **HorizontalPodAutoscaler** (HPA) | pod count follows load |

You write these as YAML files and hand them over (`kubectl apply`). You do not say "start a pod", you say "I want two", and a **control loop** compares what exists with what you asked for, again and again.

## Three things that make a model API safe to run

**Resources.** Every container declares what it needs.
- A **request** is what the scheduler reserves. It is also the base of the autoscaler's percentage: "60% CPU" means 60% *of the request*.
- A **limit** is a ceiling. Over the **memory** limit the pod is killed (`OOMKilled`) and restarted. Over a **CPU** limit it is only slowed down, even when the machine is idle, so many teams set CPU requests but no CPU limit.

**Probes.** Two different questions, two different probes.
- **Readiness:** "can this pod take traffic now?" While it fails, the Service sends it nothing and a rolling update does not continue. Use it for startup and for temporary trouble.
- **Liveness:** "is this pod stuck for good?" When it fails, Kubernetes **restarts** the container. Make it slower and more patient than readiness, or a slow start becomes a restart loop.

**Autoscaling.** The HPA reads the pods' CPU from **metrics-server**, every ~15 seconds, and sets `ceil(pods * current usage / target)`, between a minimum and a maximum. It adds pods quickly and removes them slowly (about 5 minutes of calm first), so it does not flap. When it is on, the Deployment must not fix `replicas`, or every `helm upgrade` resets the count.

## Stateless and stateful

The API keeps nothing: the model is inside the image. Pods can be killed, copied and moved freely. MLflow keeps its database and files, so it needs a **volume**, runs as **one** pod, and uses the `Recreate` strategy (stop the old pod before starting the new one) because two pods must not write to one SQLite file. Compare `chart/templates/mlflow.yaml` with the API deployment. In a real platform you would give MLflow a managed database and object storage, and then it could run as several pods too.

## Namespaces

A **namespace** is a folder inside a cluster. Names only have to be unique inside one, `kubectl` and `helm` work on one at a time (`-n mlops`), and a **ResourceQuota** can cap everything in it. Teams on a shared cluster get one each. Deleting a namespace deletes everything inside it, which makes it the cleanest way to try something and remove it.

## Helm and kind

- **kind** runs a Kubernetes cluster inside Docker containers, one container per node. It is a toy for learning, not for production, and all its nodes share the memory of your Docker VM.
- **Helm** is a package manager for YAML. A **chart** is a folder of templates plus `values.yaml`. `helm install bike chart` renders the templates with the values and applies the result as a **release** called `bike`. `helm upgrade` changes it, `helm rollback` goes back one revision. `helm template` only prints the result, which is what the tests use.

## Exercise

Run from the repo root. Colima (Docker) must be running, with `kubectl`, `helm` and `kind` installed, and `kubectl` pointing at a kind cluster. This stage uses a **namespace** called `mlops` in that cluster, so everything it creates is in one place, capped by a quota, and removed with one command. Check where `kubectl` points before you start:

```bash
kubectl config current-context
kubectl get nodes
```

Everything below uses `-n mlops`. Do not change the default namespace of your context (`kubectl config set-context --current --namespace=...`): it would affect your other work. MLflow uses about 2 GB of memory, so on a laptop with other things running, check `kubectl top nodes` first.

1. The API image comes from stage 04. Build it if `docker images bike-api:2` shows nothing (the model must be exported first, as in stage 04):

```bash
docker build -t bike-api:2 04_serving
```

2. Fill TODO 1 in `chart/values.yaml`, TODOs 2 to 4 in `chart/templates/api-deployment.yaml`, and TODO 5 in `chart/templates/hpa.yaml`. The tests render the chart with `helm` and need no cluster:

```bash
pip install -r 09_k8s_deploy/requirements.txt
pytest 09_k8s_deploy -x
```

3. Create the namespace and its quota. A **quota** caps what one namespace may use, so a mistake here cannot eat the whole cluster:

```bash
kubectl apply -f 09_k8s_deploy/namespace.yaml
kubectl describe resourcequota mlops -n mlops
```

4. A kind cluster has its own image store, separate from Docker. Put the API image on its worker nodes (use the name from `kind get clusters`, and the node names from `kubectl get nodes`), then install the chart:

```bash
kind get clusters
kind load docker-image bike-api:2 --name <cluster> --nodes <worker-node-1>,<worker-node-2>
helm install bike 09_k8s_deploy/chart -n mlops
kubectl get pods -n mlops -w
```

Wait until the API pods say `1/1 Running` (Ctrl+C stops the watch). MLflow takes longer: its image is large. If its pod shows `ImagePullBackOff` with "no such host", the node's DNS failed once. Wait, or run `docker pull ghcr.io/mlflow/mlflow:v3.18.1` and then `kind load docker-image ghcr.io/mlflow/mlflow:v3.18.1 --name <cluster> --nodes ...`.

5. Call the API through the Service. `port-forward` opens a tunnel from your laptop, and it sticks to one pod:

```bash
kubectl port-forward -n mlops svc/bike-api 8100:80
```

In another terminal send the `curl` from stage 04 to http://localhost:8100/predict. Note the model version in the answer.

6. Self-healing. Delete one API pod and watch a new one appear, with no help from you:

```bash
kubectl delete pod -n mlops -l app=bike-api --wait=false
kubectl get pods -n mlops -l app=bike-api -w
```

7. Break the readiness probe. In `api-deployment.yaml` change the readiness path to `/nope`, then upgrade:

```bash
helm upgrade bike 09_k8s_deploy/chart -n mlops
kubectl get pods -n mlops -l app=bike-api
kubectl rollout status deploy/bike-api -n mlops --timeout=30s
kubectl get endpoints bike-api -n mlops
```

The new pod stays `0/1`, the rollout waits, and the old pods keep answering. That is the point of readiness. Fix the path and upgrade again, or run `helm rollback bike -n mlops`.

8. Memory limit. The API uses about 125Mi. In `values.yaml` set both the memory request and the memory limit to `64Mi` (a limit below the request is refused), upgrade, and watch `kubectl get pods -n mlops`. The new pod restarts again and again, and the old pods keep answering. Read the reason with `kubectl describe pod -n mlops <name>` (look for `OOMKilled`). Set the values back to `256Mi` and `512Mi`.

9. Autoscaling. Your cluster needs metrics-server, which gives the HPA its numbers. Check that it exists:

```bash
kubectl top nodes
```

If that prints an error, install it (kind needs it told to accept the nodes' certificates):

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm upgrade --install metrics-server metrics-server/metrics-server -n kube-system --set 'args={--kubelet-insecure-tls}'
```

Turn the autoscaler on and put load on the API from inside the cluster (it runs for 3 minutes, and is capped at half a CPU):

```bash
helm upgrade bike 09_k8s_deploy/chart -n mlops --set autoscaling.enabled=true
kubectl apply -n mlops -f 09_k8s_deploy/loadgen.yaml
kubectl get hpa bike-api -n mlops -w
```

Watch the pods go from 1 to 5 in about 20 seconds, and the quota fill (`kubectl describe resourcequota mlops -n mlops`). Stop with `kubectl delete -n mlops -f 09_k8s_deploy/loadgen.yaml`. Scaling down takes about 5 minutes of calm. Turn the autoscaler off again with `--set autoscaling.enabled=false`, and run `kubectl delete hpa bike-api -n mlops` if it is still there.

10. MLflow keeps its data. From inside the cluster, create an experiment, delete the MLflow pod, and look again:

```bash
kubectl exec -i -n mlops deploy/bike-api -- python - <<'EOF'
import json, urllib.request
r = urllib.request.Request("http://bike-mlflow:5000/api/2.0/mlflow/experiments/create",
                           data=json.dumps({"name": "survives-restart"}).encode(), headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(r).read())
EOF
kubectl delete pod -n mlops -l app=bike-mlflow
```

When the new pod is ready, call `.../experiments/get-by-name?experiment_name=survives-restart` the same way. Then think about what would be lost if you deleted the **claim** (`kubectl delete pvc bike-mlflow-data -n mlops`, after `helm uninstall`).

11. Clean up. Deleting the namespace removes everything in it, including the quota and the volume:

```bash
helm uninstall bike -n mlops
kubectl delete namespace mlops
```

The API image stays on the nodes, which is harmless. To remove it: `docker exec <node> crictl rmi docker.io/library/bike-api:2`.

## Answer these before moving on

1. What is the difference between a readiness and a liveness probe? What goes wrong if the liveness probe is faster than the startup?
2. The autoscaler goes to its maximum and CPU is still far above 60%. What does that tell you, and what two things could you change?
3. Why does the autoscaler need CPU *requests*? What happens to the percentage if you set no request?
4. Why can the API have 5 pods while MLflow must have 1? What would you change so MLflow could have more?
5. A new model version is baked into a new image. Which Kubernetes object do you change, and what stops a bad image from taking all traffic? (Stage 10 goes further.)

## Not here

Ingress and TLS, Secrets and access control (see stage 08), a managed database for MLflow, node pools and GPUs, running anything on a real cloud cluster (EKS, GKE, AKS), and GitOps, canary releases and rollback on metrics (stage 10).
