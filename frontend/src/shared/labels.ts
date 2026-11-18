import type { Service } from './publicApi'

export const services = { HEATING: 'Отопление', HOT_WATER: 'Горячая вода' }

export function serviceLabel(service: Service | null) {
  return service ? services[service] : 'Услуга уточняется'
}

const dateFormat = new Intl.DateTimeFormat('ru-RU', {
  timeZone: 'Europe/Samara',
  day: 'numeric',
  month: 'long',
  hour: '2-digit',
  minute: '2-digit',
})

export const cityTime = (value?: string | null) => (value ? dateFormat.format(new Date(value)) : '—')
