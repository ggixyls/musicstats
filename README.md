# MusicStats API

Учебный backend для учёта прослушиваний и анализа музыкальных предпочтений.
FastAPI + PostgreSQL + Redis, Docker Compose, Jenkins, GHCR, Prometheus, Grafana,
Apache JMeter. Внешние музыкальные API не используются: данные о треках вводятся
через API. Не предназначен для публикации в Internet (нет пользовательской
аутентификации; открытые порты только в изолированной учебной сети).

## Архитектура

MacBook ARM64: Git, Docker Desktop, Jenkins (сборка, тесты), JMeter (нагрузка).
Ubuntu ARM64 VM: контейнеры API, PostgreSQL, Redis, Prometheus, Grafana и backup.
GitHub хранит код, GHCR — образы, тег равен полному SHA коммита.
Сборка и сервис работают в отдельных логических машинах, но могут делить
физические ресурсы одного MacBook; это ограничение эксперимента.

```mermaid
flowchart LR
  G[GitHub] --> J[Jenkins / Mac]
  J -->|image SHA| R[GHCR]
  J -->|SSH deploy| A
  R -->|pull| A
  JM[JMeter / Mac] --> A
  subgraph U[Ubuntu VM / Compose]
    A[FastAPI] --> D[(PostgreSQL)]
    A --> C[(Redis)]
    P[Prometheus] -->|scrape /metrics| A
    F[Grafana] --> P
    B[Backup] --> D
    B --> V[(Backup volume)]
  end
```

## Локальный запуск

```bash
cp .env.example .env
# Заменить change_me уникальными паролями, не коммитить .env.
chmod 600 .env
docker compose up -d --build --wait
curl -fsS http://localhost:8000/health
open http://localhost:8000/docs
```

Если .env уже существует, не копируйте шаблон поверх него. Пароль существующей
БД не меняется только от изменения .env: сначала необходимо ALTER ROLE.

## API

Swagger: `/docs`; OpenAPI: `/openapi.json`.

| HTTP | Путь | Назначение |
|---|---|---|
| GET | / | Информация о сервисе |
| GET | /health | Проверка подключения к БД |
| POST | /users | Создать пользователя |
| POST | /tracks | Добавить трек с исполнителем и жанром |
| GET | /tracks | Получить до 100 треков |
| GET | /genres | Справочник жанров |
| POST | /listenings | Записать прослушивание |
| GET | /statistics/{user_id} | Число прослушиваний, время, топ исполнителей |
| GET | /statistics/{user_id}/genres | Распределение времени и прослушиваний по жанрам |
| GET | /metrics | Метрики Prometheus |

Таблицы: users, artists, genres, tracks, listenings. Связи 1:N:
artists → tracks, genres → tracks, tracks → listenings, users → listenings.
Запись длительности предполагает полное прослушивание трека.

Пример (подставьте фактические ID из ответов):
```bash
curl -sS -X POST http://localhost:8000/users -H 'Content-Type: application/json' -d '{"username":"demo"}'
curl -sS -X POST http://localhost:8000/tracks -H 'Content-Type: application/json' -d '{"title":"Dreams","artist":"Fleetwood Mac","genre":"Rock","duration_seconds":257}'
curl -sS -X POST http://localhost:8000/listenings -H 'Content-Type: application/json' -d '{"user_id":1,"track_id":1}'
curl -sS http://localhost:8000/statistics/1
```

## CI/CD и развёртывание

См. [инструкцию запуска и защиты](docs/RUNBOOK.md).
В Jenkins используются существующие Credentials: `ci-db-password` (Secret text),
`ghcr-credentials` (GitHub username и PAT), `ubuntu-ssh` (SSH private key).
Jenkinsfile проверяет код (Ruff + Pytest), собирает и публикует образ,
загружает готовый образ на Ubuntu, проверяет /health, тестирует восстановление
резервной копии и запускает JMeter. Логи и отчёты сохраняются как artifacts.
Серверные секреты хранятся только в .env с правами 600.

## Нагрузка и модули

- JMeter: 5 → 10 → 20 виртуальных клиентов, 20 секунд на ступень, 2 секунды
  ramp-up, пауза между запросами 200 мс. GET tracks, POST listenings, GET statistics.
  Адрес и ID передаются через -J; проверки кода HTTP и тела ответа. Порог p95
  500 мс и ошибки ≤1% для общей нагрузки и каждой ступени. Отчёт JTL/HTML/JSON.
- Redis: кэш статистики пользователя на 60 секунд, ключ включает количество
  и максимальный ID прослушиваний; PostgreSQL snapshot REPEATABLE READ обеспечивает
  согласованность аналитики. При недоступности Redis выполняется SQL. Параметр
  use_cache=false отключает чтение и запись кэша для чистого сравнения. JMeter
  последовательно измеряет одну read-only нагрузку с кэшем и без него на одинаковых
  данных, с предварительным прогревом. Результат сравнения не гарантирует ускорения:
  учитываются реальные ресурсы VM и дополнительный запрос версии кэша.
- Backup: полная резервная копия pg_dump -Fc сразу после старта и раз в 24 часа.
  Хранение 7 дней в отдельном Docker volume. Проверка восстановления pg_restore
  в новой временной базе, проверка количества строк, временная БД удаляется.
  Backup volume на той же VM не является защитой от потери всей машины.

## Статус проверки

Исходный проект ранее прошёл 5 интеграционных тестов на MacBook. Новые конфиги
и скрипты требуют запуска на целевой инфраструктуре; результаты JMeter,
скриншоты Grafana и успешная сборка не подменяются примерами. Точка насыщения
определяется по первым нарушениям выбранных порогов; если они не нарушены,
можно утверждать только, что насыщение по SLA не найдено в изученном диапазоне.

Документация: [Jenkinsfile](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/),
[JMeter CLI](https://jmeter.apache.org/usermanual/get-started.html),
[Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
