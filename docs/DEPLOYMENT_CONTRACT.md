# Контракт приложения

Chart charts/dios-service принимает список workloads, один HTTP Service и необязательные migration и smoke команды. Kubernetes запускает все процессы из одного digest. Временный каталог доступен в /tmp, корневая файловая система read-only, токен ServiceAccount в pod не монтируется. Для Media образ запускается от UID 10001, платформа linux/amd64.

- API использует CMD из Dockerfile и порт 8000, DDF предоставляет /health/live, /health/startup, /health/ready.
- Worker запускает python -m src.bootstrap.workers, outbox запускает python -m src.bootstrap.outbox. Workers читают фиксированные очереди Media, поэтому каждому окружению нужен свой Temporal namespace.
- Миграция выполняет alembic upgrade head. Версии схемы при rolling update должны поддерживать одновременно старый и новый код. Несовместимые миграции разбивайте на расширение схемы и последующее удаление старых полей.
- Окружение получает media-runtime из своего namespace. Данные API, worker и миграции должны указывать на одну и ту же базу этого окружения. При ротации добавьте или измените config.RUNTIME_CONFIG_REVISION в values окружения, чтобы перезапустить процессы с новыми переменными.
- JSON-логи идут в stdout. Для существующего OTLP HTTP-приёмника задайте config.OBSERVABILITY_ENABLED строкой "true" и config.OTEL_EXPORTER_OTLP_ENDPOINT. Имя процесса устанавливается chart отдельно для API, worker, outbox и Jobs.

Chart рассчитан на применение через Argo CD. Порядок Alembic и smoke задают Argo hooks. helm template и helm lint подходят для локальной проверки.

Demo до первой приёмки имеет пустой digest и не запускает процессы Media. Для нового сервиса сначала определите entrypoints, probes, лимиты, зависимости и контракт миграций, затем добавляйте отдельный набор values, AppProject/Application и правила проверки кандидата.
