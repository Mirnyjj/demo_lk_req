---
updated: 2026-10-05
---

# Документация проекта — индекс

Точка входа для людей и агентов. Читать по потребности, не всё подряд. Правила ведения вики — [../AGENTS.md](../AGENTS.md), раздел «Ведение вики».

Три раздела по типу знания: `project/` меняется с каждой встречей, `engineering/` почти никогда, `integration/` только после проверки вызовом.

## project/ — знание о проекте

| Страница | Вопрос, на который отвечает |
|---|---|
| [../README.md](../README.md) | Что это за проект, зачем, какие роли, какие сервисы есть |
| [project/artifacts.md](project/artifacts.md) | Какие исходные материалы есть, что актуально, чего не хватает, ошибки прототипа |
| [project/decisions.md](project/decisions.md) | Какие решения приняты, когда и почему их нельзя предлагать заново |
| [project/tz-vs-decisions.md](project/tz-vs-decisions.md) | Где ТЗ расходится с принятыми решениями |
| [project/open-questions.md](project/open-questions.md) | Что не решено, кому задавать, первые действия |
| [project/plan.md](project/plan.md) | План реализации: этапы, заглушки вместо внешних систем, ожидаемые результаты |
| [project/organization.md](project/organization.md) | Организационные ограничения и грабли |
| [project/handoff-stage1.md](project/handoff-stage1.md) | Что сделано на этапе 1 «Вход и роли», как поднять стенд, что вернуть на решение |

## engineering/ — инструменты разработки

| Страница | Вопрос, на который отвечает |
|---|---|
| [engineering/stack.md](engineering/stack.md) | Стек фронтенда и бэкенда, обоснование выбора, форматтеры и линтеры |
| [engineering/dependencies.md](engineering/dependencies.md) | Как добавлять зависимости: анализ, одобрение, документирование |
| [engineering/testing.md](engineering/testing.md) | Чем и где тестируется портал: инструменты по слоям, стенд, сквозные сценарии, что вручную |
| [engineering/branches.md](engineering/branches.md) | Какие ветки есть, как вносить изменение, как код переходит между GitHub и GitLab |
| [engineering/deploy.md](engineering/deploy.md) | Общий порядок развёртывания и что подготовить; подробности — `DEPLOY.md` в репозитории каждой части |

## integration/ — внешние системы

| Страница | Вопрос, на который отвечает |
|---|---|
| [integration/itilium-api.md](integration/itilium-api.md) | Проверенные факты об API Itilium, контур, ловушки, состояния |

## source/ — сырые источники, не редактируются

| Файл | Что это |
|---|---|
| [source/tz.pdf](source/tz.pdf) | ТЗ, 28 страниц, не утверждено |
| [source/peredacha_del.md](source/peredacha_del.md) | Передача дел от предыдущего аналитика (14.09.2026), первоисточник decisions и organization |
| [source/api_voprosy_v2.md](source/api_voprosy_v2.md) | Вопросы по API Itilium с фактами из выгрузок (08.09.2026), первоисточник itilium-api. Отправляется подрядчику в этих формулировках |
| [source/spisok_sistem_rg.xlsx](source/spisok_sistem_rg.xlsx) | Список систем для портала с КЕ и рабочими группами Itilium (получен 30.09.2026): 46 централизованных и 18 локальных систем, название на портале, наименование и код КЕ, рабочая группа |

## Другие материалы репозитория

| Путь | Что это |
|---|---|
| [../prototype/README.md](../prototype/README.md) | Кликабельный прототип и история дизайна |
| [../scripts/README.md](../scripts/README.md) | Скрипты проверки API Itilium |
