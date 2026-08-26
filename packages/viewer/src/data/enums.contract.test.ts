import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { EDGE_TYPES } from './edgeTypes'
import type { EdgeType } from '../types'

const schemaPath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../../skills/akp-knowledge/contracts/sdg.schema.json',
)

describe('EDGE_TYPES vs sdg.schema.json', () => {
  it('espelha $defs.rel.enum', () => {
    const schema = JSON.parse(readFileSync(schemaPath, 'utf8')) as {
      $defs: { rel: { enum: string[] } }
    }
    expect([...EDGE_TYPES].sort()).toEqual([...schema.$defs.rel.enum].sort())
  })

  it('EdgeType aceita valor de catálogo', () => {
    const sample: EdgeType = 'publishes'
    expect(EDGE_TYPES.includes(sample as (typeof EDGE_TYPES)[number])).toBe(true)
  })
})
