import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from '../ui/Button'
import { Field } from '../ui/Field'

export function ShopImageField({ url, image, onChange }: {
  url?: string | null
  image: File | null | undefined
  onChange: (file: File | null) => void
}) {
  const { t } = useTranslation('admin')
  const [localUrl, setLocalUrl] = useState('')
  useEffect(() => {
    if (!image || !URL.createObjectURL) return
    const previewUrl = URL.createObjectURL(image)
    setLocalUrl(previewUrl)
    return () => URL.revokeObjectURL(previewUrl)
  }, [image])
  const preview = image ? localUrl : image === null ? '' : url

  return (
    <div className="shop-image-field">
      <div className="shop-image-controls">
        <Field label={t('shop.image.label')} hint={t('shop.image.hint')}>
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(event) => {
            const file = event.currentTarget.files?.[0]
            if (file) onChange(file)
            event.currentTarget.value = ''
          }} />
        </Field>
        {image && <small className="muted">{image.name}</small>}
        {(image || preview) && <Button variant="ghost" size="sm" onClick={() => onChange(null)}>{t('shop.image.remove')}</Button>}
      </div>
      {preview && <img src={preview} alt={t('shop.image.preview')} />}
    </div>
  )
}
