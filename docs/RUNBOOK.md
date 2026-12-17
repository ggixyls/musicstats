# Запуск после выключения ноутбука и план защиты

## 1. Восстановление

На Mac включить Docker Desktop, затем Ubuntu VM. Узнать её IP (`hostname -I`),
проверить `docker ps` без sudo. Если нет прав: `sudo usermod -aG docker "$USER"`,
полностью выйти из сессии и войти снова. Убедиться, что Docker запущен:
`sudo systemctl enable --now docker`.

Mac:
```bash
cd ~/musicstats
git status
git pull --ff-only origin main
ssh -i ~/.ssh/musicstats_deploy ggixyls@192.168.64.3 'hostname; docker ps'
brew services start jenkins-lts
```

Если Jenkins запускался из WAR, запустить прежней командой Java вместо Homebrew.
IP выше — ранее использованный адрес; при изменении заменить его.
Не обходить проверку SSH host key: проверить отпечаток ключа VM
(`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` в Ubuntu) и только затем
подтвердить его при обычном SSH-подключении.

В Ubuntu должен существовать `~/musicstats/.env` с POSTGRES_DB, POSTGRES_USER,
POSTGRES_PASSWORD, GRAFANA_PASSWORD и IMAGE_TAG. Не переписывать существующие
значения без смены реального пароля в БД. Файл не копируется в Git.
Jenkins credentials должны быть созданы с ID из README. Установлены плагины
Pipeline: Declarative, Credentials Binding, Git. Jenkins должен иметь доступ к
Docker Desktop от имени текущего пользователя.

## 2. Запуск pipeline

Открыть http://localhost:8080/job/MusicStats/ → Build with Parameters.
DEPLOY_HOST = адрес Ubuntu, IMAGE_PLATFORM = linux/arm64.
Pipeline from SCM → Git → ветка */main → Jenkinsfile.
Если локальная машина не имеет JMeter, скрипт автоматически скачает архив
Apache JMeter 5.6.3 и проверит SHA-512. Если сеть не позволяет, установить
JMeter на Mac вручную (`brew install jmeter`) и перезапустить сборку.

При успешном деплое сервисы доступны по адресам:

- http://192.168.64.3:8000/docs
- http://192.168.64.3:9090/targets
- http://192.168.64.3:3000/d/musicstats-overview/
- Jenkins: вкладка Artifacts (reports).

Дашборд и источник данных Grafana создаются автоматически. Войти как admin
с серверным паролем. Если аккаунт блокирован после ошибочных входов, дождаться
истечения блокировки, не отключать защиту.

## 3. Смена раскрытых паролей (важно)

В старой версии публичного шаблона .env.example были конкретные пароли.
Новый шаблон содержит только заглушки; старые значения могли сохраниться в
истории Git. После успешного деплоя на Ubuntu выполнить:
```bash
cd ~/musicstats
bash scripts/rotate-server-secrets.sh
```
Скрипт генерирует новые пароли, меняет реальный пароль БД, синхронизирует .env,
сбрасывает пароль Grafana и пересоздаёт контейнеры без удаления томов.
Новый пароль Grafana можно посмотреть локально: `grep '^GRAFANA_PASSWORD=' .env`.
Не публиковать вывод и не присылать пароль. Если прежний пароль использовался
для других аккаунтов или локальной БД, тоже заменить там.

## 4. Rollback

Для демонстрации нужны две разные успешные версии. После первого успеха
изменить безопасную деталь (например, описание в FastAPI), сделать commit/push,
запустить следующий pipeline. На Ubuntu:
```bash
cd ~/musicstats
grep '^IMAGE_TAG=' .env
cat .previous-image-tag
bash scripts/rollback.sh
grep '^IMAGE_TAG=' .env
docker compose -f compose.deploy.yml ps
curl -fsS http://localhost:8000/health
```
Скрипт использует локальный предыдущий образ с SHA, не собирает его. Если его
удалили, потребуется pull из GHCR с авторизацией. Откат приложения не является
откатом схемы БД; несовместимые миграции требуют отдельной стратегии.

## 5. Резервное копирование

```bash
cd ~/musicstats
docker compose -f compose.deploy.yml exec -T backup ls -lh /backups
docker compose -f compose.deploy.yml exec -T backup sh /opt/musicstats/backup-now.sh
docker compose -f compose.deploy.yml exec -T backup sh /opt/musicstats/restore-check.sh
```
Восстановление выполняется в изолированной временной БД, исходную не удаляет.
Скриншот строки RESTORE VERIFIED и количества строк приложить к отчёту.

## 6. Результаты эксперимента

Автоматические артефакты Jenkins:
- smoke.json, seed.json, restore.txt;
- mixed.jtl, mixed-html/index.html, mixed.json;
- cache-off.jtl, cache-off-html/index.html, cache-off.json;
- cache-on.jtl, cache-on-html/index.html, cache-on.json;
- cache-comparison.json.

Порог p95 = 500 мс: выбран как учебный SLO для интерактивного простого API;
не более 1% ошибочных запросов. Превышение порога хотя бы одной ступенью или
всей нагрузкой делает сборку неуспешной; результаты всё равно архивируются.
Перцентили вычисляются nearest-rank по всем сэмплам, включая ошибки.
Пропускная способность — число запросов/время измеренного интервала.
Нагрузка создаётся на Mac и идёт только на Ubuntu (внешние API не вызываются).
В БД создаётся тестовый пользователь __musicstats_load__, его синтетические
прослушивания переинициализируются при каждой сборке (20 000 строк). Реальные
записи других пользователей не удаляются.

Если first_threshold_breach = null, точка насыщения не определена в диапазоне
5–20 клиентов; для поиска границы увеличить ступени в load/generate_plans.py,
пересоздать .jmx, снова запустить эксперимент. Не утверждать достижение
насыщения без соответствующих результатов.

## 7. Что заскриншотить для Word

1. GitHub (структура и SHA); начальная проверка Docker / Swagger.
2. Успешная сборка Jenkins, все стадии; Console Output с тестами.
3. GHCR (два SHA-тега), docker compose ps на Ubuntu, /health.
4. Prometheus Targets UP; Grafana MusicStats overview во время JMeter.
5. Artifacts, HTML-дашборды JMeter и JSON метрик каждого теста.
6. Сравнение Redis cache-off/cache-on (из cache-comparison.json).
7. Результат pg_restore и список резервных копий.
8. Откат предыдущей версии: SHA до/после и /health.
9. Демонстрация остановки pipeline: временно изменить тест на заведомо неверный,
   запустить pipeline, увидеть failure на Lint and Tests, затем отменить изменение
   отдельным commit и заново запустить. Не делать это, если нет времени на исправление.

Не публиковать пароли, .env, PAT, закрытые ключи, содержимое Jenkins Credentials.
