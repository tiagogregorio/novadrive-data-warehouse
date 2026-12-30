"""Dispara uma DAG pela API do Airflow, espera terminar e mostra o estado de cada tarefa."""

import json
import os
import time
import urllib.error
import urllib.request

API = os.environ.get("AIRFLOW_URL", "http://localhost:8080")


def _chamar(caminho: str, token: str = "", corpo: dict | None = None) -> dict:
    requisicao = urllib.request.Request(
        API + caminho,
        data=None if corpo is None else json.dumps(corpo).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(requisicao, timeout=30) as resposta:
        return json.load(resposta)


def rodar(dag: str, conf: dict | None = None, limite: int = 600) -> bool:
    """Devolve True se a execução terminou com sucesso."""
    prazo = time.monotonic() + limite
    token = _chamar("/auth/token")["access_token"]
    while True:
        try:
            execucao = _chamar(f"/api/v2/dags/{dag}/dagRuns", token, {"logical_date": None, "conf": conf or {}})
            break
        except urllib.error.HTTPError as erro:
            # Logo após subir, o Airflow ainda pode não ter lido o arquivo da DAG.
            if erro.code != 404 or time.monotonic() > prazo:
                raise
            time.sleep(3)

    caminho = f"/api/v2/dags/{dag}/dagRuns/{execucao['dag_run_id']}"
    print(f"{dag} iniciada. Aguardando...", flush=True)
    while (estado := _chamar(caminho, token)["state"]) not in ("success", "failed"):
        if time.monotonic() > prazo:
            raise TimeoutError(f"{dag} não terminou em {limite} segundos")
        time.sleep(2)

    tarefas = _chamar(f"{caminho}/taskInstances", token)["task_instances"]
    for tarefa in sorted(tarefas, key=lambda t: t["start_date"] or "9"):
        print(f"  {tarefa['state']:<16} {tarefa['task_id']}")
    print(f"Resultado: {estado}")
    return estado == "success"
