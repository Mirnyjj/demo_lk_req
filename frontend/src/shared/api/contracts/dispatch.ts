import type { Service } from '../public'

export type Priority = 'P1' | 'P2' | 'P3'
export type Staff = {
  id: number
  username: string
  name: string
  role: 'DISPATCHER' | 'ADMIN'
}
export type District = { id: number; name: string; city: string }
export type Bbox = [number, number, number, number]
export type Catalog = { districts: District[]; bbox: Bbox }
export type Building = { id: number; label: string }
export type Versioned = { id: string; version: number }
export type Page<T> = {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
export type Audit = {
  id?: string
  action: string
  created_at?: string
  occurred_at?: string
  actor?: Staff | null
  reason?: string
}
export type Membership = {
  report_id: string
  incident_id: string
  building_id: number
  original_building_id: number
  address: string
  received_at: string
  linked_at: string
  ended_at: string | null
  linked_reason: string
  end_reason: string | null
}

export type Incident = Versioned & {
  building_id: number
  building: string
  district: string
  service: Service
  state: 'OPEN' | 'INVESTIGATING' | 'RESOLVED' | 'MERGED'
  assignee: { id: number; name: string; username: string; email: string } | null
  first_received_at: string
  last_received_at: string
  created_at: string
  window_evaluated_at: string
  current_auto_priority: Priority
  current_auto_reasons: string[]
  peak_auto_priority: Priority
  peak_auto_reasons: string[]
  peak_auto_at: string | null
  manual_priority: Priority | null
  manual_priority_reason: string | null
  effective_priority: Priority
  vote_count: number
  vote_building_ids: number[]
  active_buildings: Building[]
  historical_buildings: Building[]
  needs_review: boolean
  review_reasons: string[]
  linked_repair_id: string | null
  last_linked_repair_id: string | null
  repair_coverage_issues: { building_id: number; reason: string }[]
  target_id: string | null
  repairs?: Repair[]
  memberships?: Membership[]
  audit?: Audit[]
}

export type Report = Versioned & {
  building_id: number
  address: string
  description: string | null
  explicit_service: Service | null
  service: Service | null
  symptom: string
  classification_source: string | null
  classifier_version: string | null
  service_choice_confirmed: boolean
  service_mismatch: boolean
  state: string
  processing_reason: string | null
  matched_repair_id: string | null
  completed_repair_id: string | null
  incident_id: string | null
  received_at: string
  processing_requested_at: string
  updated_at: string
  processing_revision: number
  processed_revision: number | null
  failed_revision: number | null
  processing_attempts: number
  cluster_excluded_reason: string | null
  memberships?: Membership[]
  repair_links?: {
    repair_id: string
    linked_at: string
    ended_at: string | null
    reason?: string
  }[]
  audit?: Audit[]
}

export type RepairState = 'DRAFT' | 'SCHEDULED' | 'ACTIVE' | 'COMPLETED' | 'CANCELLED'
export type RepairBuilding = Building & { services: Service[] }
export type RepairInput = {
  service: Service
  type: 'PLANNED' | 'EMERGENCY'
  status: RepairState
  description: string
  source: string
  building_ids: number[]
  planned_start: string | null
  eta: string | null
  actual_completed_at: string | null
}

export type Repair = RepairInput &
  Versioned & {
    buildings: RepairBuilding[]
    processed_version: number | null
    processing_failed_version: number | null
    processing_attempts: number
    updated_at: string
  }

export type Queue = 'incidents' | 'reports'
export type View = Queue | 'repairs'
export type Filters = {
  state: string
  service: string
  priority: string
  district_id: string
  created_from: string
  created_to: string
}
