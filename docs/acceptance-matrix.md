# Матрица приёмки AC-01–AC-41

Источник сценариев: `Heat_Dispatcher_TZ.md`, §11. Актуальные изменения объёма: отмена зон и группировки по зонам; группировка по адресу/услуге; обязательный личный кабинет жителя. Эта матрица — карта имеющихся доказательств, а не заявление о прохождении всех AC.

**Правило статуса:** «есть тест-кандидат» означает, что найден релевантный автоматизированный тест. Это не подтверждает, что тест запускался отдельно в этой итерации или полностью доказывает весь AC. Подтверждение выполнения — полный CI run на SHA и последующая сверка конкретных assertions. «Нужно дополнить» означает, что тест покрывает лишь часть условия либо не проверяет требуемый стык.

| AC | Сценарий | Найденные тесты | Оценка покрытия / что осталось |
|---|---|---|---|
| AC-01 | Ремонт отопления скрывает голос сигнала | `test_recovery.py; test_public_contract.py` | Нужна явная проверка публичного статуса и отсутствия голоса в группе |
| AC-02 | Будущий ремонт/другая услуга не подменяют текущую | `test_public_contract.py; test_repair_processing_live.py` | Требуется проверить обе ветви в одном сценарии |
| AC-03 | Просроченный ETA активной работы | `test_public_contract.py; test_resident_portal.py` | Публичная формулировка и статус требуют отдельного подтверждения |
| AC-04 | UNKNOWN требует ручной классификации | `test_public_contract.py; test_dispatch_workflow.py` | Проверить переход после ручного решения |
| AC-05 | Порог независимых голосов создаёт один инцидент | `test_acceptance_races.py; test_dispatch_workflow.py` | Есть конкурентный сценарий; обычные границы порога отдельно |
| AC-06 | Повторы одной сессии/разные услуги/вне окна не достигают порога | `test_dispatch_workflow.py; test_acceptance_lifecycle.py` | Нужна сводная проверка всех вариантов |
| AC-07 | Конкурентное достижение порога | `test_acceptance_races.py` | Есть PostgreSQL transaction test |
| AC-08 | P2 близость больницы, затем P1 при включении дома | `test_acceptance_lifecycle.py` | Тест подтверждает исторический приоритет; последовательность P2→P1 проверить отдельно |
| AC-09 | Повтор POST с прежним ключом идемпотентен | `test_public_contract.py; test_resident_portal.py; resident.spec.mjs; security-journeys.spec.mjs` | Потеря ответа после принятого POST и offline/retry проверены через UI: история содержит ровно одну запись; конфликт тела проверяется backend |
| AC-10 | Два диспетчера: одно назначение и 409 | `test_acceptance_races.py; test_dispatch_workflow.py` | Есть PostgreSQL concurrency test |
| AC-11 | Публикация ремонта: полное/частичное покрытие | `test_repair_processing_live.py; test_acceptance_extended.py` | Нужно подтвердить полный API сценарий и UI |
| AC-12 | Несколько активных ремонтов требуют ручной проверки | `test_acceptance_extended.py` | Есть тест AMBIGUOUS_REPAIR |
| AC-13 | Redis down после приёма: сохранение и восстановление | `test_recovery.py; test_outbox.py` | Есть broker-down сценарий |
| AC-14 | WebSocket reconnect/REST recovery | `test_websocket.py; live-connection.test.ts; live-refresh.test.ts; live.spec.mjs` | 26.11: общий quality + реальные pong/reconnect E2E успешны; зависший CONNECTING восстанавливается по таймауту. 30s polling заменён fallback при недоступном WS |
| AC-15 | Гость/неизвестная ссылка не раскрывают данные | `test_public_contract.py; test_resident_boundaries.py; security-journeys.spec.mjs` | Браузер: чужой статус 404, сотруднический API 403 жителю, истечение cookie очищает кабинет, CSRF не создаёт запись; полная сверка всех endpoint/ролей отдельно |
| AC-16 | После resolve старые голоса не воскресают | `test_acceptance_lifecycle.py; test_acceptance_merge.py; dispatcher-acceptance.spec.mjs` | Реальный UI: три независимых жителя → resolve → все прежние сигналы INCIDENT_RESOLVED → новый сигнал WAITING_CLUSTER без нового инцидента |
| AC-17 | Ручной приоритет и сброс | `test_acceptance_lifecycle.py; dispatcher-acceptance.spec.mjs` | Браузерный P1 → автоматический P3 с API-проверкой manual_priority; historical peak отдельно backend |
| AC-18 | Мобильность и клавиатурная навигация | `responsive.spec.mjs; account.spec.mjs; ui-acceptance.spec.mjs` | Реальный resize 320–1920, текст 200%, Escape/Enter/возврат focus, длинные адреса; Linux reflow дополнительно. Полный WCAG и физические устройства не подтверждены |
| AC-19 | Завершение ремонта сохраняет историю и исключает голоса | `test_repair_processing_live.py; test_acceptance_extended.py` | Требуется отдельная проверка внутри окна и инцидента |
| AC-20 | Отмена ремонта не выдаёт ложное завершение | `test_acceptance_extended.py; test_repair_processing_live.py` | Есть отмена и повторная обработка |
| AC-21 | Изменение покрытия ремонта пересчитывает старые и новые дома | `test_acceptance_extended.py; test_repair_revisions.py` | Есть сценарий удаления дома из покрытия |
| AC-22 | Merge дедуплицирует сессию, сохраняет target owner/priority/history | `test_acceptance_merge.py` | Есть PostgreSQL integration tests |
| AC-23 | Reclassify перенесённого сигнала пересчитывает target | `test_acceptance_merge.py` | Есть регрессионный тест |
| AC-24 | Старая задача не отменяет ручную классификацию | `test_acceptance_extended.py` | Есть тест старой revision |
| AC-25 | Несколько изменений покрытия и duplicate delivery | `test_repair_revisions.py; test_repair_processing_live.py` | Требуется проверить именно A→B→C до первого process |
| AC-26 | Граница окна и периодический пересчёт | `test_dispatch_workflow.py; test_acceptance_lifecycle.py` | Нужен точный тест now−60 минут и задержки ≤20s |
| AC-27 | Подтверждение конфликтующей услуги до POST | `test_public_contract.py` | Есть CSRF/idempotency/confirmation test |
| AC-28 | Повтор после истечения токена и изменённое тело | `test_public_contract.py` | Есть stale-token exact replay и 409 изменённого тела |
| AC-29 | Публичные статусы UNKNOWN/error/resolved/completed/scheduled | `test_public_contract.py; test_resident_portal.py` | Нужна таблица всех публичных ответов |
| AC-30 | Старая ссылка показывает актуальный реестр без нового голоса | `test_resident_portal.py; test_public_contract.py` | Нужно подтвердить future/history комбинацию |
| AC-31 | Фильтры очереди/карты, bbox и MAP_TOO_DENSE | `test_map_contract.py; test_address_heatmap.py; heatmap.spec.mjs; map-acceptance.spec.mjs` | Браузер: общий контрольный сигнал при услуге/районе/статусе/приоритете/периоде, bbox сохраняет общий счётчик; инъекция MAP_TOO_DENSE проверяет ошибку и восстановление UI. Настоящий лимит подтверждён PostgreSQL-тестом; нагрузка карты отдельно |
| AC-32 | История RepairRevision отличает принятый до/после завершения | `test_repair_revisions.py; test_repair_processing_live.py` | 26.11: PostgreSQL регрессия проверяет received_at = actual_completed_at и более поздний сигнал при смене услуги; первый REPAIR_COMPLETED, второй WAITING_CLUSTER. Полный набор истории оценивается отдельно |
| AC-33 | Закрытые сигналы не возвращаются через classify/reprocess | `test_acceptance_lifecycle.py; test_recovery.py` | Есть REPORT_FINALIZED regression |
| AC-34 | Независимые ReporterSession и две сессии сотрудников | `dispatcher-acceptance.spec.mjs; live.spec.mjs; test_resident_portal.py` | Три отдельных resident-контекста дают три голоса; два сотрудника получают live-изменения, несохранённый черновик не теряется. Конкурентный claim/409 отдельно PostgreSQL |
| AC-35 | Peak P1 сохраняется после исправления и ручного P3 | `test_acceptance_lifecycle.py` | Есть тест historical priority |
| AC-36 | Redis down + лимит + idempotent replay | `test_recovery.py; test_address_rate_limit.py` | Есть broker-down и rate-limit tests |
| AC-37 | Одновременная публикация второго ремонта и обработка | `test_repair_processing_live.py; test_repair_revisions.py` | Нужен конкурентный PostgreSQL тест точного race |
| AC-38 | Покрытие активных домов не зависит от окна | `test_acceptance_lifecycle.py; test_repair_processing_live.py` | Требуется проверить empty active set и historical signals |
| AC-39 | Пять ошибок, остановка reconcile и ручной reprocess | `test_recovery.py; test_outbox.py` | Есть тест пяти ошибок для сигнала. 26.11: readiness считает ошибку текущей версии ремонта и сбрасывает счётчик после reprocess; это не полная проверка пяти попыток ремонта |
| AC-40 | Граница 24h idempotency и 30d public link | `test_recovery.py; test_public_contract.py` | Есть expiry boundary ссылки; срок idempotency требует отдельного теста |
| AC-41 | Ручное объединение инцидентов одной услуги из разных домов | `test_acceptance_merge.py` | Дельта заменила смежность зон. PostgreSQL-тесты проверяют сохранение обоих домов и истории, маршрутизацию позднего сигнала и отказ для разных услуг. Suite прошёл в [Full CI](https://github.com/Mirnyjj/demo_lk_req/actions/runs/45994118412) |

## Сводка

- Найдены тест-кандидаты для всех 41 исходных AC, но это **не равно 41/41 принятому**.
- AC-41 проверяется по [дельте адресного обслуживания](../openspec/changes/address-coverage-heatmap/specs/dispatcher/spec.md#scenario-ручное-объединение). Объединение инцидентов из разных домов допустимо в пределах одной услуги.
- AC-14 изменён решением по WebSocket: REST fallback действует во время недоступности сокета, а не по фиксированному 30-секундному интервалу при здоровом соединении.
- Дополнение о личном кабинете, регистрации, новых услугах и address/service grouping переопределяет соответствующие исторические условия ТЗ 1.1.
- Следующий шаг: проверить тесты по каждому AC, устранить пробелы в покрытии, выполнить полный CI и отдельно провести браузерную/нагрузочную приёмку. До этого полная приёмка этапа 6 остаётся незавершённой.
