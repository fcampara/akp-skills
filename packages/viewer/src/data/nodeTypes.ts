export const NODE_TYPES = [
  'service',
  'api',
  'event',
  'topic',
  'subscription',
  'database',
  'domain',
  'concept',
  'participant',
  'external_system',
  'adr',
  'document',
  'activity',
  'layout',
  'library',
  'analysis',
] as const
export type NodeType = (typeof NODE_TYPES)[number]
