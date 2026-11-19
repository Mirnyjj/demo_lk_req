import { expect, it } from 'vitest'
import { rememberVersion, shouldRefresh } from '../src/entities/dispatch-record/model/liveEvents'
import { isNewerStatus } from '../src/entities/service/lib/statusOrder'

it('игнорирует доставленное дважды событие и версии из уже известного состояния', () => {
  const versions = new Map<string, number>()
  const seen = new Set<string>()
  const base = { entity_type: 'incident', entity_id: 'a-1' } as const
  rememberVersion(versions, base.entity_type, base.entity_id, 5)
  expect(shouldRefresh({ ...base, event_id: 'e1', version: 4 }, versions, seen)).toBe(false)
  expect(shouldRefresh({ ...base, event_id: 'e2', version: 5 }, versions, seen)).toBe(false)
  expect(shouldRefresh({ ...base, event_id: 'e3', version: 6 }, versions, seen)).toBe(true)
  expect(shouldRefresh({ ...base, event_id: 'e3', version: 6 }, versions, seen)).toBe(false)
  expect(rememberVersion(versions, base.entity_type, base.entity_id, 4)).toBe(false)
  expect(versions.get('incident:a-1')).toBe(5)
})

it('упорядочивает публичные ответы по серверному времени вычисления', () => {
  expect(isNewerStatus('2026-11-18T08:10:00+02:00', '2026-11-18T06:09:59Z')).toBe(true)
  expect(isNewerStatus('2026-11-18T06:10:00Z', '2026-11-18T08:11:00+02:00')).toBe(false)
})
