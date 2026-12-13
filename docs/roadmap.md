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

Текущий статус: этап 1 завершён и опубликован; этап 2 завершён и готов к коммиту. Приложение проверено локально и в Docker, все три контейнера прошли healthcheck, выполнены проверки PostgreSQL и ClickHouse. Этапы 3-7 не начаты. Автоматизированные проверки можно добавлять вместе с соответствующей функциональностью, а на этапе 6 объединить их в pipeline.

## Коммиты

Первый этап сохранён коммитом `2850f71` и опубликован в ветке `main`. Удалённый репозиторий `origin` подключён к `https://github.com/mihalnaqq/workout-tracker.git`.

Для сохранения подготовленного второго этапа в папке проекта:

```powershell
git add app requirements.txt Dockerfile docker-compose.yml .dockerignore .env.example README.md docs
git diff --cached --stat
git commit -m "feat: bootstrap application and docker services"
git push
```
