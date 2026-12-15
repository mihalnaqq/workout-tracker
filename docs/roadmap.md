# Этапы разработки

Работа выполняется по одному этапу. После реализации проверяется результат, обновляется README и создаётся отдельный коммит. Переход к следующему этапу выполняется в следующей части работы. Названия коммитов ниже являются предложениями.

| Этап | Результат | Проверка перед коммитом | Сообщение коммита |
| --- | --- | --- | --- |
| 1. Описание и проектирование | README, требования, модель данных, план и настройки Git | Документы согласованы с индивидуальным вариантом ТЗ | `docs: define workout tracker scope and development plan` |
| 2. Основа приложения и контейнеры | Python/FastAPI, конфигурация, `/health`, Swagger UI, Dockerfile, Compose с PostgreSQL и ClickHouse, `.env.example` | Сборка и запуск сервисов, healthcheck, открытие Swagger UI | `feat: bootstrap application and docker services` |
| 3. Основная база данных | SQL-схема из 4 таблиц, ограничения, индекс, слой подключений | Создание схемы на пустой БД, проверки связей и ограничений | `feat: add postgres schema and database access` |
| 4. Учёт тренировок | CRUD профилей, упражнений, тренировок и подходов; фильтры истории, валидация и логирование | Полный сценарий записи тренировки, исправления, удаления и обработки ошибок | `feat: implement workout tracking operations` |
| 5. Аналитика | Таблица ClickHouse, синхронизация снимка, недельный SQL-запрос и метод аналитики | Сверка с ручным расчётом, повторный запуск, исправления и удаления, ошибка загрузки | `feat: add clickhouse workout analytics` |
| 6. Тесты и CI/CD | pytest и GitHub Actions с сервисами БД, тестами и сборкой образа | Бизнес-правила, CRUD и интеграции с реальными БД; успешный запуск pipeline после публикации | `ci: add automated tests and docker build pipeline` |
| 7. Подготовка к сдаче | Демонстрационные данные, окончательная инструкция запуска, описание индекса и аналитики | Полный запуск по README в чистом окружении | `docs: add demo data and project walkthrough` |

Текущий статус: этапы 1-4 сохранены коммитами. Этап 5 завершён, его изменения подготовлены в индексе Git. Этап 6 реализован поверх него: pytest, GitHub Actions, отчёт тестов, сборка и HTTP-проверка контейнера. Локально прошли все 27 тестов и 48 вложенных проверок, workflow проверен actionlint. После отправки коммитов нужно дождаться первого успешного запуска Actions. По реализации остался этап 7: демонстрационные данные, окончательная документация и проверка запуска с нуля.

## Коммиты

Первый этап сохранён коммитом `2850f71`, второй - `b4d65b0`, третий - `2e210a0`, четвёртый - `f71d4a5`. Удалённый репозиторий `origin` подключён к `https://github.com/mihalnaqq/workout-tracker.git`.

Этап 5 уже подготовлен в индексе, а изменения этапа 6 оставлены в рабочей папке. Чтобы сохранить их отдельно, выполните команды по порядку. Перед первым коммитом не запускайте `git add .`, иначе этапы смешаются:

```powershell
git diff --cached --stat
git commit -m "feat: add clickhouse workout analytics"
git add .github/workflows/ci.yml pytest.ini requirements-dev.txt scripts/smoke_test.py .gitignore README.md docs/ci.md docs/roadmap.md
git diff --cached --stat
git commit -m "ci: add automated tests and docker build pipeline"
git push
```

Затем проверьте последний запуск во вкладке [Actions](https://github.com/mihalnaqq/workout-tracker/actions). Настройка и чтение результатов описаны в [руководстве CI](ci.md).
