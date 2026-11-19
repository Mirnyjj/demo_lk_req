export type EntityType = 'incident' | 'report' | 'repair' | 'repair_processing' | 'catalog'

export type LiveEvent = {
  event_id: string
  entity_type: EntityType
  entity_id: string
  version: number
}

export function rememberVersion(
  versions: Map<string, number>,
  type: EntityType,
  id: string,
  version: number,
) {
  const key = `${type}:${id}`
  if (version < (versions.get(key) ?? 0)) return false
  versions.set(key, version)
  return true
}

export function shouldRefresh(event: LiveEvent, versions: Map<string, number>, seen: Set<string>) {
  if (seen.has(event.event_id)) return false
  seen.add(event.event_id)
  if (seen.size > 512) {
    const oldest = seen.values().next().value
    if (oldest) seen.delete(oldest)
  }
  return event.version > (versions.get(`${event.entity_type}:${event.entity_id}`) ?? 0)
}
