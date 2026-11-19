import type { Service } from '@/shared/api'

export const services: Record<Service, string> = {
  HEATING: 'Отопление',
  HOT_WATER: 'Горячая вода',
  POWER: 'Электроэнергия',
  COLD_WATER: 'Холодная вода',
  WASTEWATER: 'Водоотведение',
}

export function serviceLabel(service: Service | null) {
  return service ? services[service] : 'Услуга уточняется'
}
