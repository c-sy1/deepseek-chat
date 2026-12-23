export default function BrandMark({ withText = true }) {
  return (
    <span className="brand">
      <span className="brand-mark" aria-hidden="true">
        DS
      </span>
      {withText ? <span>DeepSeek</span> : null}
    </span>
  )
}
