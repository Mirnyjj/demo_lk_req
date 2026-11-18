# AGENTS.md

## Проект

Что это, зачем и как устроены репозитории — [README.md](README.md). Вики — [docs/index.md](docs/index.md), читать по потребности.

## Стек и инструменты

- Стек, библиотеки, форматтеры — [docs/engineering/stack.md](docs/engineering/stack.md).
- Чем и где тестируется — [docs/engineering/testing.md](docs/engineering/testing.md).
- Ветки: изменения только в ветке от `develop`, слияние в `develop` после проверки на стенде, в `main` попадает только `develop` — [docs/engineering/branches.md](docs/engineering/branches.md).

## Архитектура и соглашения

- Фронтенд — Feature-Sliced Design: стандартные слои и сегменты, импорт только из нижних слоёв через публичный `index.ts`.
- Бэкенд — Django Styleguide (HackSoft): модели, `services.py`, `selectors.py`, тонкие обработчики запросов.
- Длина файла — не более 150 строк. Проверяется линтером в настройках каждого сервиса, не вручную.
- Секреты и адреса внешних систем — только из переменных окружения, без значений по умолчанию в коде.

## Перед началом задачи

1. [docs/project/decisions.md](docs/project/decisions.md): решения, которые уже оспаривались и закрыты. Не предлагать отклонённые варианты.
2. Если задача касается ТЗ: [docs/project/tz-vs-decisions.md](docs/project/tz-vs-decisions.md). ТЗ не утверждено и отстаёт от решений, приоритет у решений.
3. Если задача касается интеграции: [docs/integration/itilium-api.md](docs/integration/itilium-api.md).

## Раскладка репозитория

- `docs/` — вики, индекс [docs/index.md](docs/index.md).
- `prototype/` — кликабельный прототип, [prototype/README.md](prototype/README.md). Его ошибки в код не переносить.
- `scripts/` — проверка API Itilium, [scripts/README.md](scripts/README.md). Скрипт записи не запускать без согласования.
- `workspace/AGENTS.md` — инструкция рабочей папки `support-portal/`, туда ведёт символьная ссылка `ln -s support-portal-docs/workspace/AGENTS.md AGENTS.md`.

## Ведение вики

- Новый документ или факт: положить источник в `docs/source/`, обновить затронутые страницы и дату `updated` в их шапке, новый источник отметить в [docs/project/artifacts.md](docs/project/artifacts.md).
- Новое решение: запись в decisions.md с датой и обоснованием сразу; закрытый вопрос переносится туда из open-questions.md. Что считается общим решением — `workspace/AGENTS.md`.
- Факты об API Itilium — только после проверки вызовом.
- ТЗ читать через `pdftotext docs/source/tz.pdf -` без `-layout`.
- Одна страница — один вопрос; у страницы шапка с `updated`; история изменений — в коммитах. Индекс есть у каждой папки, чьё содержимое не перечислено индексом уровнем выше.
- После правок проверить: ссылки ведут на существующие файлы, каждая страница есть в индексе.
