# Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `Cannot connect to the Docker daemon` | O Docker Desktop está fechado | Abra o Docker Desktop e espere iniciar |
| `port is already allocated` | Outro programa usa a porta 8080, 8081 ou 5433 | Encerre o programa ou troque o primeiro número da porta no `docker-compose.yml` |
| `No space left on device` | Disco cheio | `docker system df` mostra o uso. `docker builder prune` limpa o cache de construção |
| Airflow reinicia ou não fica `healthy` | Pouca memória | Reserve pelo menos 4 GB para o Docker |
| Dashboard mostra erro 403 | O pipeline ainda não terminou pela primeira vez | Execute `docker compose exec airflow python -m novadrive pipeline` |
| `dbt_build` falhou | Um teste encontrou dado inválido | Veja o log da tarefa. Se usou `preco_invalido`, rode o cenário `corrigir` |
| Mudança no código não aparece | A imagem é a antiga | `docker compose up --build --detach` |

Comandos úteis:

```bash
docker compose ps
docker compose logs airflow --tail 100
docker compose down --volumes    # recomeça do zero e apaga os dados locais
```
