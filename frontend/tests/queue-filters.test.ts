import { createPinia, setActivePinia } from 'pinia'
import { expect, it, vi } from 'vitest'
import { effectScope, ref } from 'vue'
import { useQueue } from '../src/widgets/dispatch-workspace/model/useQueue'
import type { Repair, View } from '../src/shared/api/contracts/dispatch'

it('не подставляет строку из прежнего фильтра при устаревшем ответе', async () => {
  setActivePinia(createPinia())
  const active: Repair = {
    id: 'repair-one',
    version: 3,
    status: 'ACTIVE',
    service: 'HEATING',
    type: 'PLANNED',
    description: 'Замена задвижки',
    source: 'Бригада',
    building_ids: [],
    buildings: [],
    planned_start: null,
    eta: null,
    actual_completed_at: null,
    updated_at: '2026-11-19T10:00:00Z',
    processing_attempts: 0,
    processed_version: 3,
    processing_failed_version: null,
  }
  vi.stubGlobal('fetch', (path: string) => {
    const state = new URL(path, 'http://localhost').searchParams.get('state')
    const repair = state === 'DRAFT' ? { ...active, version: 2, status: 'DRAFT' } : active
    return Promise.resolve(Response.json({ count: 1, previous: null, next: null, results: [repair] }))
  })
  const scope = effectScope()
  try {
    const queue = scope.run(() => useQueue(ref<View>('repairs'), ref(0), new Map()))!
    await vi.waitFor(() => expect(queue.listing.value?.results).toEqual([active]))
    queue.filters.state = 'DRAFT'
    await vi.waitFor(() => expect(queue.listing.value?.results).toEqual([]))
  } finally {
    scope.stop()
    vi.unstubAllGlobals()
  }
})
