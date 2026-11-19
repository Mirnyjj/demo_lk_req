import { services } from '../shared/labels'
import type { Service } from '../shared/publicApi'

export const serviceOptions = (Object.keys(services) as Service[]).map((value) => ({
  value,
  label: services[value],
}))
