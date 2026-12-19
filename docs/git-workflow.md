# Работа с ветками

В проекте используются две постоянные ветки:

- `develop` - текущая разработка. Здесь создаются новые коммиты и выполняется обычный `git push`.
- `main` - версия, принимаемая через pull request после успешных проверок. Прямые push в неё запрещены.

Ранее созданные коммиты сохранены. Ветка `develop` создана от актуального состояния `main`, поэтому содержит весь проект и дальнейшие изменения. Переписывать старую историю для введения веток не требуется.

## Обычная работа

В PowerShell из папки проекта:

```powershell
git switch develop
git pull --ff-only
git status
```

Измените нужные файлы и проверьте результат. Затем добавьте только файлы текущего этапа. Например, если изменена инструкция:

```powershell
git add docs/api.md
git diff --cached --stat
git commit -m "docs: clarify workout examples"
git push origin develop
```

Проверить текущую ветку можно командой `git branch --show-current`. Перед внесением изменений она должна показывать `develop`. `git push` без аргументов также отправляет текущую ветку в её upstream; в этой рабочей копии для `develop` настроен `origin/develop`.

## Перенос готовой работы в main

1. Отправьте изменения в `develop` и дождитесь успешных проверок Actions.
2. Откройте [сравнение main и develop](https://github.com/mihalnaqq/workout-tracker/compare/main...develop).
3. Нажмите **Create pull request**. Проверьте направления: **base: main**, **compare: develop**.
4. Опишите, что изменилось и как это проверено. Дождитесь зелёного статуса `test-and-build` на самом pull request.
5. Нажмите **Merge pull request** и подтвердите слияние. Для постоянной ветки `develop` удобно использовать обычное **Create a merge commit**, чтобы сохранять общую историю.
6. Не удаляйте `develop` после слияния: в ней продолжается разработка.

Pull request - запрос на включение изменений одной ветки в другую. Проект выполняется одним человеком, поэтому обязательное одобрение второго участника не требуется. Проверки CI должны пройти.

После слияния обновите локальные ветки и вернитесь к разработке:

```powershell
git fetch origin
git switch main
git pull --ff-only
git switch develop
git merge --ff-only origin/main
git push origin develop
```

Эта последовательность предполагает, что после отправки pull request в `develop` не появились новые коммиты. Если `--ff-only` отказывается выполнять обновление, не используйте принудительный push: сначала нужно разобраться с расхождением истории.

## Защита main

На GitHub правило защиты `main` требует pull request и успешный статус `test-and-build`, включая работу владельца репозитория. Принудительный push и удаление ветки запрещены. Для индивидуального проекта число обязательных одобрений - 0. Настройки находятся в **Settings → Branches**.

В репозитории также есть локальный hook [.githooks/pre-push](../.githooks/pre-push). Он останавливает отправку в удалённую ветку `main`, в том числе команду `git push origin develop:main`. Работа с `develop` разрешена.

В текущей рабочей папке hook уже подключён. После клонирования проекта на другой компьютер подключите его один раз:

```powershell
git config --local core.hooksPath .githooks
```

Настройка `core.hooksPath` относится только к этой копии репозитория и не переносится при клонировании. Hook предотвращает случайную отправку с компьютера; правило GitHub защищает ветку на сервере. Механизмы описаны в [документации Git](https://git-scm.com/docs/githooks#_pre_push) и [документации защищённых веток GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
