import type { EntityType, LiveEvent } from '@/entities/dispatch-record'

export function readLiveMessage(data: unknown): LiveEvent | 'pong' | null {
  if (typeof data !== 'string') return null
  try {
    const event = JSON.parse(data)
    if (event?.type === 'pong') return 'pong'
    const entity = String(event?.entity_type).toLowerCase()
    if (
      typeof event?.event_id !== 'string' ||
      typeof event.entity_id !== 'string' ||
      !Number.isInteger(event.version) ||
      !['incident', 'report', 'repair', 'repair_processing', 'catalog'].includes(entity)
    )
      return null
    return { ...event, entity_type: entity as EntityType }
  } catch {
    return null
  }
}
