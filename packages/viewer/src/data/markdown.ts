export function markdownUrl(source: string): string {
  const want = source.replace(/\\/g, '/').replace(/^\.\//, '')
  return `/knowledge/doc?source=${encodeURIComponent(want)}`
}
