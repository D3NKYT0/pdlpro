import { Plus } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ItemIcon } from '../ItemIcon'
import { PackageBoxIcon } from '../icons'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { Empty, Loading } from '../programs/ProgramUI'
import { ItemModifiersSummary } from '../inventory/ItemModifiersSummary'
import type { ApiShopItem, ShopPackage } from '../../services/api'
import type { ShopTab } from './useShopPage'

function ShopProduct({ name, image, icon, children, price, action, disabled, onAdd }: {
  name: string
  image?: string | null
  icon: ReactNode
  children: ReactNode
  price: string
  action: string
  disabled: boolean
  onAdd: () => void
}) {
  return (
    <article className="shop-product">
      {image && <img className="shop-product-art" key={image} src={image} alt="" loading="lazy"
        onError={(event) => { event.currentTarget.hidden = true }} />}
      <div className="shop-product-body">
        <span className="shop-product-icon">{icon}</span>
        <div className="shop-product-info">
          <h3>{name}</h3>
          {children}
        </div>
      </div>
      <div className="shop-product-footer">
        <strong>{price}</strong>
        <Button type="button" size="sm" disabled={disabled} onClick={onAdd}>
          <Plus size={16} aria-hidden="true" />
          {action}
        </Button>
      </div>
    </article>
  )
}

export function ShopCatalog({
  tab,
  items,
  packages,
  pending,
  busy,
  money,
  onAddItem,
  onAddPackage,
}: {
  tab: Exclude<ShopTab, 'history'>
  items?: ApiShopItem[]
  packages?: ShopPackage[]
  pending: boolean
  busy: boolean
  money: (value: string | number) => string
  onAddItem: (id: string) => void
  onAddPackage: (id: string) => void
}) {
  const { t } = useTranslation('panel')
  const rows = tab === 'items' ? items : packages
  const empty = !pending && !(rows?.length)

  return (
    <Card className="shop-catalog">
      <div className="shop-section-heading">
        <h2>{tab === 'items' ? t('shop.catalog.itemsTitle') : t('shop.catalog.packagesTitle')}</h2>
        <b>{rows?.length ?? 0}</b>
      </div>
      {pending ? <Loading /> : null}
      <div className="shop-product-grid">
        {tab === 'items'
          ? items?.map((item) => (
              <ShopProduct key={item.id} name={item.name} image={item.image_url}
                icon={<ItemIcon itemId={item.item_id} name={item.name} size={52} />}
                price={t('shop.coins', { value: money(item.price) })}
                action={t('shop.catalog.add')} disabled={busy} onAdd={() => onAddItem(item.id)}>
                <p>{t('shop.catalog.units', { count: item.quantity, quantity: item.quantity })}</p>
                <ItemModifiersSummary {...item} />
              </ShopProduct>
            ))
          : packages?.map((pack) => (
              <ShopProduct key={pack.id} name={pack.name} image={pack.image_url}
                icon={<PackageBoxIcon />} price={t('shop.coins', { value: money(pack.total_price) })}
                action={t('shop.catalog.addPackage')} disabled={busy || !pack.contents.length} onAdd={() => onAddPackage(pack.id)}>
                <div className="shop-package-contents">
                  {pack.contents.map((line, index) => (
                    <span className="shop-delivery-line" key={index}>
                      <ItemIcon itemId={line.item_id} size={22} />
                      <span className="shop-delivery-label">
                        {t('shop.catalog.packLine', { quantity: line.grant_quantity, name: line.name })}
                        <ItemModifiersSummary {...line} />
                      </span>
                    </span>
                  ))}
                </div>
              </ShopProduct>
            ))}
      </div>
      {empty ? <Empty>{t('shop.catalog.empty')}</Empty> : null}
    </Card>
  )
}
