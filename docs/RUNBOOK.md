# Приёмка, продвижение и откат

## Stage

Проверьте статус Argo, процессы и внутренний маршрут. Подставьте имя своего домена. При TLS с внутренним CA добавьте его в системные доверенные сертификаты.

```bash
kubectl -n argocd get app media-stage -o jsonpath='{.status.sync.status} {.status.health.status} {.status.operationState.phase}{"\n"}'
kubectl -n dios-stage rollout status deploy/media-api
kubectl -n dios-stage rollout status deploy/media-worker
kubectl -n dios-stage rollout status deploy/media-outbox
curl --fail https://media.stage.dios.internal/health/ready
```

Первую поставку принимайте после Synced, Healthy и Succeeded. Выполните с тестовой учётной записью загрузку файла через presigned URL, дождитесь результата обработки Temporal/ClamAV и проверьте скачивание через CDN. Этот сценарий проверяет то, чего не покрывает readiness. При отказе посмотрите события и журналы

```bash
kubectl -n dios-stage get events --sort-by=.lastTimestamp
kubectl -n dios-stage logs job/media-migration
kubectl -n dios-stage logs job/media-smoke
kubectl -n dios-stage logs deploy/media-worker --since=15m
```

Успешные hook Jobs удаляются. Статус операции сохраняется в Argo. Для ImagePullBackOff проверьте доступ containerd к GHCR, для ошибки расшифровки проверьте сертификат, namespace и имя. При 503 проверьте PostgreSQL, права HeadBucket, имя и доступность S3_BUCKET. Зависший Ingress диагностируйте по status.loadBalancer.ingress и объявленному IP Traefik.

## Demo

Из свежей ветки review, созданной от main dios-deployments, выполните `python3 scripts/approve-demo.py` на рабочем месте с правами чтения целевого кластера. Скрипт сопоставит запись release/media-stage, источник завершившейся операции Argo, образ и готовность всех трёх Deployments. Он подготовит environments/demo/release.json к PR. Приложите к PR результат загрузки/скачивания и исходный запуск CI. После review и merge Argo применит тот же digest к отдельным данным Demo. При первой установке подготовьте демонстрационные данные отдельно.

## Откат

Для Stage в main установите automatic в false в environments/stage/promotion.json и дождитесь завершения активного promotion. В рабочей ветке release/media-stage восстановите только environments/stage/release.json из известного исправного коммита, проверьте его digest и сделайте новый Git-коммит. Для Demo восстановите environments/demo/release.json через обычный PR. Argo применит изменение и повторит smoke. Возврат automatic в true разрешает повторное продвижение текущего успешного main Media, поэтому сначала опубликуйте исправление.

Откат образа оставляет схему БД в текущем состоянии. При несовместимой миграции остановите продвижение и восстановите данные в отдельное recovery-окружение по инструкции dios-infra. До переключения проверьте совместимость схемы, наличие объектов и контрольную выдачу файла.

## Изолированный запуск

Подготовьте namespace и отдельные зависимости с уникальными credentials. Для dios-perf используйте собственные тестовые данные. Пример для одноразового E2E из двух локальных checkout. Выполняйте в административной сессии Ubuntu с kubeconfig стенда. Приватный файл test-42.env должен указывать на ресурсы этого прогона.

```bash
ns=dios-test-42
sudo bash ../dios-infra/scripts/prepare-namespace.sh "$ns"
kubectl -n "$ns" create secret generic media-runtime --from-env-file="$HOME/.config/dios/test-42.env"
git fetch origin main refs/heads/release/media-stage:refs/remotes/origin/release/media-stage
revision=$(git rev-parse origin/main)
digest=$(git show origin/release/media-stage:environments/stage/release.json | jq -r .release.digest)
python3 scripts/temporary.py "$ns" "$revision" "$digest" | kubectl apply -f -
kubectl -n argocd get app "media-$ns"
```

Запускайте проверки после Succeeded. Для E2E доступны Service media:8000 внутри namespace или port-forward. Эти Applications не создают общий Ingress. По завершении удалите конкретный Application через kubectl delete application -n argocd и дождитесь удаления его ресурсов, затем удалите соответствующий временный namespace, временные БД, бакеты и Temporal namespace. В автоматическом прогоне эту уборку выполняет завершающий шаг даже после ошибки. Изоляция CPU и памяти одного хоста ограничена, поэтому Perf запускайте вне демонстраций.
