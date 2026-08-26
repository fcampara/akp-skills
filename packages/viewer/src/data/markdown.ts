export function markdownUrl(source: string): string {
  const want = source.replace(/\\/g, '/').replace(/^\.\//, '')
  return `/knowledge/doc?source=${encodeURIComponent(want)}`
}

export async function loadMarkdown(source: string): Promise<string | null> {
  try {
    const res = await fetch(markdownUrl(source))
    if (!res.ok) return null
    return await res.text()
  } catch {
    return null
  }
}
