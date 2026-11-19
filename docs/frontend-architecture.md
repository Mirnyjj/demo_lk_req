# Фронтенд: Feature-Sliced Design

Обновлено: 19.11.2026. Основание: поручение пользователя перевести организацию кода на FSD. Правила: [слои](https://feature-sliced.design/docs/reference/layers), [срезы и сегменты](https://feature-sliced.design/docs/reference/slices-segments), [публичные API](https://feature-sliced.design/docs/reference/public-api).

## Слои и ответственность

| Слой | Срезы / сегменты | Ответственность |
| --- | --- | --- |
| `app` | `providers`, `styles`, `App.vue`, `main.ts` | Vue/Pinia bootstrap, router и guards, оболочка и глобальная тема |
| `pages` | `resident`, `account`, `account-login`, `dispatch`, `report`, `not-found` | Сборка шести маршрутов; приватные части страницы, например история ЛК |
| `widgets` | `dispatch-workspace`, `address-status`, `site-header` | Очереди/карточки/live/карта, карточка работ по адресу, навигация |
| `features` | `dispatch-actions`, `resident-account`, `report-submission` | Изменение адресов/сигналов/ремонтов, регистрация/профиль, форма и безопасный повтор обращения |
| `entities` | `session`, `address`, `service`, `dispatch-record` | Сеанс жителя и сотрудника, адресный UI/подсказки, услуги и статусы работ, состояния/версии оперативных записей |
| `shared` | `api`, `ui`, `lib` | HTTP/REST-клиент и wire DTO, Select UI kit, формат даты и адаптер Яндекс |

Срезы организованы по сегментам `ui`, `model`, `lib`, когда соответствующий код нужен. Пустые сегменты не создаются. Глобальные классы темы сохранены в `app/styles`, адресный UI и стили диспетчерского виджета находятся рядом со своим UI. Vendor Select и его MIT License сохранены в `shared/ui/select/primitive`.

```text
frontend/src/
  app/                   # main.ts → providers/router.ts → App.vue
  pages/<route>/
    index.ts             # default export страницы для lazy route
    ui/
  widgets/<slice>/
    index.ts             # публичный вход
    ui/ model/ lib/      # только необходимые сегменты
  features/<slice>/
    index.ts
    ui/ model/
  entities/<slice>/
    index.ts
    ui/ model/ lib/
  shared/
    api/                 # HTTP и transport DTO, не состояние приложения
    ui/                  # AppSelect и primitives
    lib/                 # дата, внешний картографический адаптер
```

## Импорты

Псевдоним `@` указывает на `frontend/src` и настроен одинаково для Vite, Vitest и TypeScript.

```ts
// Страница собирается из нижних слоёв.
import { AddressStatus } from '@/widgets/address-status'
import { useResidentForm } from '@/features/report-submission'
import { useResidentAccount } from '@/entities/session'
import { AppSelect } from '@/shared/ui'

// Внутри своего среза — прямой относительный импорт, не свой index.ts.
import { useSubmission } from './useSubmission'
```

Срез зависит только от нижних слоёв: `app → pages → widgets → features → entities → shared`. Импорты соседних срезов одного слоя запрещены. Исключения FSD: App и Shared не разделены на бизнес-срезы, их сегменты могут зависеть друг от друга. Внешний импорт другого среза или Shared-сегмента проходит через его `index.ts`. В публичных API нет `export *`.

Обе Pinia-модели находятся в `entities/session`: они описывают две роли одного cookie-сеанса, поэтому очистка профиля при смене роли не создаёт зависимости feature → feature. Имена stores, sessionStorage-ключи, REST endpoints и URL страниц сохранены.

`shared/api` содержит тонкий клиент существующего REST API и транспортные DTO. Его endpoint-функции не принимают решений о правах, услугах или группировке. Состояние сессии находится в entities, сценарий отправки — в features, бизнес-расчёты остаются на сервере. Координаты транспортного адреса не зависят от загрузчика Яндекс.

## Проверки

- `npm run lint` запускает ESLint с правилом `fsd/boundaries` и AST-проверку графа импортов `tools/check-import-cycles.mjs`.
- ESLint запрещает верхние слои, соседние срезы, чужие приватные модули, импорт своего публичного индекса из внутреннего файла и wildcard exports. Проверяются обычные/type-only импорты, реэкспорты и литеральные lazy imports.
- Проверка графа разбирает TypeScript и Vue scripts, проверяет разрешимость локальных импортов и отсутствие циклов, включая type-only и lazy связи.
- `npm run typecheck`, `npm test`, `npm run build` проверяют типы, прежние поведенческие сценарии и production-сборку. `python tools/quality.py frontend` запускает полную батарею и ограничение 150 строк.
- White-box тесты в `frontend/tests` обращаются к внутренним модулям осознанно; они не являются production-срезами и не расширяют публичный API ради тестирования.
- `tools/e2e` использует приложение через браузер и HTTP; его сценарии не зависят от расположения исходников.

Точка входа HTML: `/src/app/main.ts`. Каждый маршрут импортирует публичный вход страницы динамически. Tailwind сканирует перенесённые Select primitives через `shared/ui/select/styles.css`.
