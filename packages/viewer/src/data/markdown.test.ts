import { describe, expect, it } from 'vitest'
import { markdownUrl } from './markdown'

describe('markdownUrl', () => {
  it('encodeia source relativo', () => {
    expect(markdownUrl('docs/architecture/services/foo.md')).toBe(
      '/knowledge/doc?source=docs%2Farchitecture%2Fservices%2Ffoo.md',
    )
  })
})
