import { SEVERITY_LABEL, type Seal } from '../data/freshness'

/** Selo de frescor: texto + cor (nunca só cor). */
export function FreshnessSeal({ seal, prefix }: { seal: Seal; prefix?: string }) {
  return (
    <span className={`seal seal-${seal.severity}`} title={`${SEVERITY_LABEL[seal.severity]}: ${seal.label}`}>
      {prefix ? `${prefix}: ` : ''}
      {seal.label}
    </span>
  )
}

export function SealList({ seals, prefix }: { seals: Seal[]; prefix?: string }) {
  if (!seals.length) return null
  return (
    <span className="seals">
      {seals.map((s) => (
        <FreshnessSeal key={s.code} seal={s} prefix={prefix} />
      ))}
    </span>
  )
}
