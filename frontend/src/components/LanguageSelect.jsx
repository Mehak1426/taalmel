import { LANGUAGES } from '../i18n.js'

export default function LanguageSelect({ value, onChange, label }) {
  return (
    <label className="lang-select">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>{l.label}</option>
        ))}
      </select>
    </label>
  )
}
