/** Carrega markdown SSOT sob demanda (Vite glob). */

const modules = import.meta.glob('../../docs/**/*.md', {
  query: '?raw',
  import: 'default',
}) as Record<string, () => Promise<string>>

function normalizeSource(source: string): string {
  return source.replace(/\\/g, '/').replace(/^\.\//, '')
}

export async function loadMarkdown(source: string): Promise<string | null> {
  const want = normalizeSource(source)
  // source típico: docs/architecture/glossary/PU.md
  const key = Object.keys(modules).find((k) => {
    const norm = k.replace(/\\/g, '/')
    return norm.endsWith(want) || norm.endsWith(`/${want}`) || norm.includes(`/${want}`)
  })
  if (!key) return null
  try {
    return await modules[key]()
  } catch {
    return null
  }
}
