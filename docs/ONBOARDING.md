# Первый запуск Media

1. Опубликуйте подготовленные файлы dios-infra и dios-deployments в своих main. Настройте защиту main в dios-deployments с проверкой Validate deployments и review изменений Demo, chart, workflows и AppProject. Разрешите workflow запись contents в release/media-stage. Для Stage создайте начальную ветку один раз из опубликованного main командой ниже. В main хранится стартовая запись с реальным digest, последующие обновления видны в ветке Stage.
2. Установите платформу по README в dios-infra. Нужны kubectl, kubeseal версии v0.41.2, Python 3 и доступ администратора только для первоначальной настройки. Для команд kubectl и kubeseal на сервере в административной root-сессии выполните `export PATH="/usr/local/lib/dios/bin:$PATH" KUBECONFIG=/etc/rancher/k3s/k3s.yaml`. На рабочем месте используйте отдельный ограниченный kubeconfig внутреннего кластера. Пакеты kubectl и kubeseal установите из официальных релизов. Для публичного репозитория Argo достаточно анонимного чтения; для private заранее зарегистрируйте в Argo CD read-only deploy key.
3. Подготовьте данные по отдельности для Stage и Demo. PostgreSQL должен иметь отдельные БД и роли с правами миграции только в своей БД. Для паролей PostgreSQL используйте случайные URL-safe значения, DDF собирает строку подключения. Создайте отдельные S3 originals/renditions и ключ доступа к ним, отдельный Temporal namespace и адреса доступных ClamAV и IAM. CDN должен вести в хранилище своего окружения, принимать клиентский presigned URL и использовать согласованный с Media секрет. Настройте разрешение DNS из pod и со стороны браузера. Адрес localhost и Compose service name по умолчанию внутри pod указывают не на Compose-сервер.
4. Создайте строго привязанный к namespace зашифрованный secret. Получите публичный сертификат из вашего кластера, сверьте отпечаток с администратором, заполните приватный файл вне checkout и выполните команды ниже. Повторите для Demo с собственным файлом. При доступном публичном образе GHCR pull Secret не требуется. Если пакет private, запечатайте в том же namespace docker-registry Secret ghcr-readonly с правом pull, задайте ему sync wave "-3", добавьте в kustomization и укажите imagePullSecrets: [ghcr-readonly] в values.
5. Если внутренние имена отличаются, измените http.host в environments/{stage,demo}/media.yml и добавьте соответствующие DNS и virtual hosts на действующем прокси. Опубликуйте эти изменения и только зашифрованные файлы в main. Примените bootstrap из актуального checkout. После изменения ApplicationSet или AppProject повторите apply. Используйте runbook для приёмки.

Из корня актуального dios-deployments на машине с правом записи в Git один раз выполните

```bash
git fetch origin main
git push origin refs/remotes/origin/main:refs/heads/release/media-stage
```

На административной машине с kubectl и доступом к целевому кластеру

```bash
umask 077
mkdir -p "$HOME/.config/dios"
kubeseal --controller-name sealed-secrets-controller --controller-namespace kube-system --fetch-cert > "$HOME/.config/dios/sealing.pem"
cp environments/media.env.example "$HOME/.config/dios/stage.env"
# Заполните все пустые значения в stage.env.
bash scripts/seal-runtime.sh stage "$HOME/.config/dios/stage.env" "$HOME/.config/dios/sealing.pem"
```

В environments/stage/secrets/kustomization.yaml укажите `resources: [media-runtime.json]`. Проверьте diff и выполните аналогичные действия для Demo до первого продвижения. Для активации из опубликованного main

```bash
kubectl apply -k clusters/internal/bootstrap
kubectl -n argocd get applicationsets,applications
kubectl -n dios-stage get deploy,pods,job,ingress
```

Запуск Reconcile Media Stage вручную в Actions безопасен для уже установленного digest. Штатный push в Media обрабатывается при следующей сверке. В GitHub нет kubeconfig, SSH-ключей сервера или токенов Argo.
