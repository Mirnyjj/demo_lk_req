import { services } from './labels'
import type { Service } from '@/shared/api'

export const serviceOptions = (Object.keys(services) as Service[]).map((value) => ({
  value,
  label: services[value],
}))
