import { createPinia, setActivePinia } from 'pinia'
import { afterEach, expect, it, vi } from 'vitest'
import { getDetail, operate } from '../src/shared/api/dispatch'
import { useAction } from '../src/features/dispatch-actions/model/useAction'

afterEach(() => vi.unstubAllGlobals())

it('назначает сотрудника и восстанавливает карточку после конфликта версии', async () => {
  setActivePinia(createPinia())
  let incident = { id: 'incident-one', version: 3, state: 'OPEN' }
  let refreshVersion = 0
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (url.endsWith('/public/session')) return Response.json({ csrf_token: 'token' })
    if (url.endsWith('/dispatch/incidents/incident-one')) return Response.json(incident)
    if (url.endsWith('/dispatch/incidents/incident-one/claim')) {
      const body = JSON.parse(String(options.body))
      if (new Headers(options.headers).get('X-CSRFToken') !== 'token') {
        return Response.json({}, { status: 403 })
      }
      if (body.version !== incident.version) {
        return Response.json({ code: 'VERSION_CONFLICT' }, { status: 409 })
      }
      incident = {
        ...incident,
        version: incident.version + 1,
        state: 'INVESTIGATING',
      }
      return Response.json(incident)
    }
    return Response.json({}, { status: 404 })
  })
  const action = useAction(() => refreshVersion++)
  expect(await action.run(() => operate('incidents', incident.id, 'claim', { version: 3 }))).toBe(true)
  expect(await action.run(() => operate('incidents', incident.id, 'claim', { version: 3 }))).toBe(false)
  const details = await getDetail<typeof incident>('incidents', incident.id, new AbortController().signal)
  expect(details).toMatchObject({ state: 'INVESTIGATING', version: 4 })
  expect(refreshVersion).toBe(2)
})
