# DIOS Deployments

Здесь описана доставка Media на внутренний K3s. Stage автоматически выбирает проверенный образ GHCR из успешного CI main. Demo получает тот же digest после приёмки. Временные Test, Perf, Recovery и Sandbox создаются по запросу.

1. Установите K3s и контроллеры по [инструкции dios-infra](https://github.com/Andr171p/dios-infra).
2. Подготовьте зависимости и секреты, создайте ветку Stage и подключите Argo по [порядку первого запуска](docs/ONBOARDING.md).
3. Проверьте Stage, выполните бизнес-сценарий и продвигайте версию по [операционной инструкции](docs/RUNBOOK.md).

[Архитектура окружений](docs/ARCHITECTURE.md) · [Контракт chart и DDF](docs/DEPLOYMENT_CONTRACT.md)

Для локальной проверки установите Helm 3, kubectl с Kustomize, Bash и Python 3 с PyYAML. Из корня выполните `bash scripts/validate.sh`.
