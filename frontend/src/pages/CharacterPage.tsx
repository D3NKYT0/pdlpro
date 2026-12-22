import { useResourceControls } from '../contexts/ResourceControlsContext'
import { MicroResource } from '../components/programs/MicroResource'
import { useAsyncAction } from '../hooks/useAsyncAction'
import { Card } from '../components/ui/Card'
import { apiErrorMessage } from '../lib/errors'
import { Field } from '../components/ui/Field'
import { Button } from '../components/ui/Button'
import { useRef, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import toast from 'react-hot-toast'
import {
  ArrowLeft,
  Crown,
  Eye,
  MapPin,
  Package,
  Pencil,
  Scissors,
  ShieldOff,
  Skull,
  Store,
  Undo2,
  UsersRound,
  VenusAndMars,
} from 'lucide-react'
import { formatServicePrice, getClassName } from '../lib/lineage'
import { formatCompactQuantity } from '../lib/formatters'
import { formatDate, formatDuration } from '../components/rankings/rankingsFormat'
import { inventoryApi, isApiError, lineageApi, serviceAvailable } from '../services/api'
import { ExtensionSlotOutlet } from '../extensions'
import { CharacterAvatar } from '../components/character/CharacterAvatar'
import { CharacterBagPanel } from '../components/character/CharacterBagPanel'
import { CharacterPaperdoll } from '../components/character/CharacterPaperdoll'
import { CharacterSkillsPanel } from '../components/character/CharacterSkillsPanel'
import {
  CharacterItemDetailModal,
  type CharacterItemDetail,
} from '../components/character/CharacterItemDetailModal'

function CrestLabel({ crest, label, alt }: { crest?: string | null; label: string; alt: string }) {
  return (
    <span className="character-crest-value">
      {crest ? <img src={`data:image/png;base64,${crest}`} alt={alt} className="character-crest" /> : null}
      <span>{label}</span>
    </span>
  )
}

export function CharacterPage() {
  const resourceOn = useResourceControls()
  const { t } = useTranslation('panel')
  const { login = '', charId = '' } = useParams()
  const queryClient = useQueryClient()
  const id = Number(charId)
  const characters = useQuery({
    queryKey: ['characters', login],
    queryFn: () => lineageApi.characters(login),
    enabled: Boolean(login),
  })
  const prices = useQuery({ queryKey: ['service-prices'], queryFn: lineageApi.servicePrices })
  // Equipamentos e bag vêm da API do inventário: com o módulo desligado ela recusa a consulta.
  const inventoryOn = resourceOn('inventory')
  const equipmentCardOn = inventoryOn || resourceOn('accounts-skills')
  const shortcuts = [
    { code: 'inventory', to: '/panel/inventory', icon: Package, label: 'inventory' },
    { code: 'marketplace', to: '/panel/marketplace', icon: Store, label: 'marketplace' },
    { code: 'game-stores', to: '/stores', icon: Store, label: 'stores' },
  ].filter((item) => resourceOn(item.code))
  const equipment = useQuery({
    queryKey: ['character-equipment', login, id],
    queryFn: () => inventoryApi.equipment(id, login),
    enabled: inventoryOn && Boolean(login) && Number.isFinite(id) && id > 0,
  })
  const bagItems = useQuery({
    queryKey: ['character-bag-items', login, id],
    queryFn: () => inventoryApi.gameItems(id, login),
    enabled: inventoryOn && Boolean(login) && Number.isFinite(id) && id > 0,
  })
  const skills = useQuery({
    queryKey: ['character-skills', login, id],
    queryFn: () => lineageApi.characterSkills(id, login),
    enabled: resourceOn('accounts-skills') && Boolean(login) && Number.isFinite(id) && id > 0,
  })
  const [nickname, setNickname] = useState('')
  const [sex, setSex] = useState<'M' | 'F' | ''>('')
  const [town, setTown] = useState('')
  const [hairStyle, setHairStyle] = useState(0)
  const [hairColor, setHairColor] = useState(0)
  const [face, setFace] = useState(0)
  const [submitting, setSubmitting] = useState<string | null>(null)
  const [selectedItem, setSelectedItem] = useState<CharacterItemDetail | null>(null)
  const action = useAsyncAction()
  const operation = useRef<{ payload: string; key: string } | null>(null)
  function requestKey(service: string, value: string) {
    const payload = JSON.stringify([login, id, service, value])
    if (operation.current?.payload !== payload) operation.current = { payload, key: crypto.randomUUID() }
    return operation.current.key
  }
  const char = (characters.data ?? []).find((item) => Number(item.char_id) === id)
  const missing = characters.isSuccess && Number.isFinite(id) && !char
  const offline = Boolean(char && !char.online)
  const equippedItems = equipment.data ?? []
  const towns = prices.data?.catalog?.towns ?? []
  const appearance = prices.data?.catalog?.appearance
  const hairMax = char?.sex === 1 ? appearance?.hair_style_max_female ?? 6 : appearance?.hair_style_max_male ?? 4
  const colorMax = appearance?.hair_color_max ?? 3
  const faceMax = appearance?.face_max ?? 2

  async function refreshCharacter() {
    await queryClient.invalidateQueries({ queryKey: ['characters', login] })
  }

  async function onChangeNickname(event: FormEvent) {
    event.preventDefault()
    const result = await action.run(async () => {
      setSubmitting('nick')
      try {
        await lineageApi.changeNickname(login, id, nickname, requestKey('nickname', nickname))
        toast.success(t('character.toast.nicknameChanged'))
        setNickname('')
        operation.current = null
        await refreshCharacter()
        await queryClient.invalidateQueries({ queryKey: ['wallet'] })
      } finally { setSubmitting(null) }
    })
    if (!result.ok && !result.skipped) toast.error(apiErrorMessage(result.error, t('character.toast.nicknameError')))
  }

  async function onChangeSex(event: FormEvent) {
    event.preventDefault()
    if (sex !== 'M' && sex !== 'F') return
    const result = await action.run(async () => {
      setSubmitting('sex')
      try {
        await lineageApi.changeSex(login, id, sex, requestKey('sex', sex))
        operation.current = null
        toast.success(t('character.toast.sexChanged'))
        await refreshCharacter()
        await queryClient.invalidateQueries({ queryKey: ['wallet'] })
      } finally { setSubmitting(null) }
    })
    if (!result.ok && !result.skipped) toast.error(apiErrorMessage(result.error, t('character.toast.sexError')))
  }

  async function onUnstuck() {
    const result = await action.run(async () => {
      setSubmitting('unstuck')
      try {
        await lineageApi.unstuck(login, id)
        toast.success(t('character.toast.unstuckDone'))
      } finally { setSubmitting(null) }
    })
    if (!result.ok && !result.skipped) toast.error(apiErrorMessage(result.error, t('character.toast.unstuckError')))
  }

  async function onTeleport(event: FormEvent) {
    event.preventDefault()
    if (!town) return
    const result = await action.run(async () => {
      setSubmitting('teleport')
      try {
        await lineageApi.teleport(login, id, town, requestKey('teleport', town))
        operation.current = null
        toast.success(t('character.toast.teleportDone'))
        await queryClient.invalidateQueries({ queryKey: ['wallet'] })
      } finally { setSubmitting(null) }
    })
    if (!result.ok && !result.skipped) toast.error(apiErrorMessage(result.error, t('character.toast.teleportError')))
  }

  async function onAppearance(event: FormEvent) {
    event.preventDefault()
    const value = `${hairStyle},${hairColor},${face}`
    const result = await action.run(async () => {
      setSubmitting('appearance')
      try {
        await lineageApi.changeAppearance(login, id, hairStyle, hairColor, face, requestKey('appearance', value))
        operation.current = null
        toast.success(t('character.toast.appearanceDone'))
        await refreshCharacter()
        await queryClient.invalidateQueries({ queryKey: ['wallet'] })
      } finally { setSubmitting(null) }
    })
    if (!result.ok && !result.skipped) toast.error(apiErrorMessage(result.error, t('character.toast.appearanceError')))
  }

  async function onClear(kind: 'karma' | 'pk') {
    const send = kind === 'karma' ? lineageApi.clearKarma : lineageApi.clearPk
    const result = await action.run(async () => {
      setSubmitting(kind)
      try {
        await send(login, id, requestKey(kind, ''))
        operation.current = null
        toast.success(t(`character.toast.${kind}Done`))
        await refreshCharacter()
        await queryClient.invalidateQueries({ queryKey: ['wallet'] })
      } finally { setSubmitting(null) }
    })
    if (!result.ok && !result.skipped) toast.error(apiErrorMessage(result.error, t(`character.toast.${kind}Error`)))
  }

  return (
    <div className="account-page character-page">
      <Card as="header" className="account-hero" data-theme-part="page-header">
        <div className="character-hero-identity">
          {char ? (
            <CharacterAvatar name={char.name} classId={char.class_id} race={char.race} sex={char.sex} size="xl" />
          ) : null}
          <div>
            <Link className="character-back" to="/panel/accounts">
              <ArrowLeft aria-hidden="true" />
              {t('character.backToAccounts')}
            </Link>
            <span className="panel-eyebrow">{t('character.eyebrow')}</span>
            <h1>{char?.name ?? t('character.fallbackName')}</h1>
            <p className="muted">
              {t('character.summary', {
                login,
                className: getClassName(char?.class_id),
                level: char?.level ?? '—',
              })}
            </p>
          </div>
        </div>
        {char ? (
          <span className={`account-status-pill ${char.online ? 'is-active' : ''}`}>
            {char.online ? t('character.online') : t('character.offline')}
          </span>
        ) : null}
      </Card>

      {characters.isLoading ? <Card as="div" className="account-empty-state">{t('character.loading')}</Card> : null}
      {characters.isError ? (
        <Card as="div" className="account-empty-state">
          <UsersRound aria-hidden="true" />
          <strong>{t('character.errorTitle')}</strong>
          <span>{isApiError(characters.error) ? characters.error.message : t('character.errorHint')}</span>
        </Card>
      ) : null}
      {missing ? (
        <Card as="div" className="account-empty-state">
          <UsersRound aria-hidden="true" />
          <strong>{t('character.missingTitle')}</strong>
          <span>{t('character.missingHint')}</span>
        </Card>
      ) : null}

      {char ? (
        <div className={`character-overview-grid${equipmentCardOn ? '' : ' is-single'}`}>
          {equipmentCardOn ? <Card className="character-equipment">
            {inventoryOn ? <>
            <div className="account-section-heading">
              <div>
                <span className="panel-eyebrow">{t('character.equipment.eyebrow')}</span>
                <h2>{t('character.equipment.title')}</h2>
              </div>
              <span className="character-readonly-chip">
                <Eye aria-hidden="true" />
                {t('character.equipment.readonly')}
              </span>
            </div>

            <div className="character-equipment-summary">
              <Package aria-hidden="true" />
              <strong>{equippedItems.length}</strong>
              <span>{t('character.equipment.equipped', { count: equippedItems.length })}</span>
            </div>

            <CharacterPaperdoll
              items={equippedItems}
              loading={equipment.isLoading}
              error={equipment.isError}
              onSelect={setSelectedItem}
            />

            <CharacterBagPanel
              items={bagItems.data ?? []}
              loading={bagItems.isLoading}
              error={bagItems.isError}
            />

            </> : null}

            <MicroResource code="accounts-skills"><CharacterSkillsPanel
              key={id}
              skills={skills.data ?? []}
              loading={skills.isLoading}
              error={skills.isError}
            /></MicroResource>
          </Card> : null}

          <div className="character-overview-side">
            <Card className="character-sheet">
            <div className="account-section-heading">
              <div className="character-sheet-identity">
                <CharacterAvatar name={char.name} classId={char.class_id} race={char.race} sex={char.sex} size="sm" />
                <div>
                  <span className="panel-eyebrow">{t('character.infoEyebrow')}</span>
                  <h2>{char.name}</h2>
                </div>
              </div>
              {char.is_clan_leader ? (
                <span className="account-login-chip">
                  <Crown aria-hidden="true" />
                  {t('character.clanLeader')}
                </span>
              ) : null}
            </div>
            <dl className="character-stats">
              <div>
                <dt>{t('character.stats.title')}</dt>
                <dd>{char.title || '—'}</dd>
              </div>
              <div>
                <dt>{t('character.stats.level')}</dt>
                <dd>{char.level}</dd>
              </div>
              <div>
                <dt>{t('character.stats.baseClass')}</dt>
                <dd>{getClassName(char.class_id)}</dd>
              </div>
              <div>
                <dt>{t('character.stats.sex')}</dt>
                <dd>{char.sex === 1 ? t('character.female') : t('character.male')}</dd>
              </div>
              <div>
                <dt>{t('character.stats.online')}</dt>
                <dd>{char.online ? t('character.yes') : t('character.no')}</dd>
              </div>
              <div>
                <dt>{t('character.stats.clan')}</dt>
                <dd>
                  <CrestLabel
                    crest={char.clan_crest_base64}
                    label={char.clan_name || t('character.stats.noClan')}
                    alt={t('character.stats.clanCrest')}
                  />
                </dd>
              </div>
              <div>
                <dt>{t('character.stats.ally')}</dt>
                <dd>
                  <CrestLabel
                    crest={char.ally_crest_base64}
                    label={char.ally_name || t('character.stats.noAlly')}
                    alt={t('character.stats.allyCrest')}
                  />
                </dd>
              </div>
              <div>
                <dt>{t('character.stats.adena')}</dt>
                <dd title={String(char.adena ?? 0)}>{formatCompactQuantity(char.adena ?? 0)}</dd>
              </div>
              <div>
                <dt>{t('character.stats.karma')}</dt>
                <dd>{char.karma ?? 0}</dd>
              </div>
              <div>
                <dt>{t('character.stats.onlineTime')}</dt>
                <dd>{formatDuration(char.online_time ?? 0)}</dd>
              </div>
              <div>
                <dt>{t('character.stats.lastAccess')}</dt>
                <dd>{formatDate(char.last_access ?? 0)}</dd>
              </div>
              <div>
                <dt>{t('character.stats.pvp')}</dt>
                <dd>{char.pvp}</dd>
              </div>
              <div>
                <dt>{t('character.stats.pk')}</dt>
                <dd>{char.pk}</dd>
              </div>
            </dl>
            {!offline ? (
              <p className="character-offline-hint">{t('character.offlineHint')}</p>
            ) : null}
          </Card>

          <div className="grid cols-2 character-services">
            {resourceOn('accounts-nickname') && (!prices.data || serviceAvailable(prices.data, 'CHANGE_NICKNAME')) ? (
              <Card>
                <div className="account-form-title">
                  <Pencil aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.nickname.title')}</h3>
                    <p>{t('character.services.nickname.hint', { price: formatServicePrice(prices.data?.CHANGE_NICKNAME) })}</p>
                  </div>
                </div>
                <form className="account-action-form" onSubmit={onChangeNickname}>
                  <Field>
                    {t('character.services.nickname.field')}
                    <input
                      value={nickname}
                      onChange={(event) => setNickname(event.target.value)}
                      minLength={2}
                      maxLength={16}
                      required
                      disabled={!offline}
                    />
                  </Field>
                  <Button type="submit" disabled={!offline || submitting !== null}>
                    {submitting === 'nick' ? t('character.services.nickname.submitting') : t('character.services.nickname.submit')}
                  </Button>
                </form>
              </Card>
            ) : null}

            {resourceOn('accounts-sex') && (!prices.data || serviceAvailable(prices.data, 'CHANGE_SEX')) ? (
              <Card>
                <div className="account-form-title">
                  <VenusAndMars aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.sex.title')}</h3>
                    <p>{t('character.services.sex.hint', { price: formatServicePrice(prices.data?.CHANGE_SEX) })}</p>
                  </div>
                </div>
                <form className="account-action-form" onSubmit={onChangeSex}>
                  <Field>
                    {t('character.services.sex.field')}
                    <select value={sex} onChange={(event) => setSex(event.target.value as 'M' | 'F' | '')} required disabled={!offline}>
                      <option value="">{t('character.services.sex.placeholder')}</option>
                      <option value="M">{t('character.male')}</option>
                      <option value="F">{t('character.female')}</option>
                    </select>
                  </Field>
                  <Button type="submit" disabled={!offline || submitting !== null}>
                    {submitting === 'sex' ? t('character.services.sex.submitting') : t('character.services.sex.submit')}
                  </Button>
                </form>
              </Card>
            ) : null}

            {resourceOn('accounts-unstuck') ? (
              <Card>
                <div className="account-form-title">
                  <Undo2 aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.unstuck.title')}</h3>
                    <p>{t('character.services.unstuck.hint', { price: formatServicePrice(prices.data?.UNSTUCK) })}</p>
                  </div>
                </div>
                <p className="muted">{t('character.services.unstuck.description')}</p>
                <Button type="button" onClick={() => void onUnstuck()} disabled={!offline || submitting !== null}>
                  {submitting === 'unstuck' ? t('character.services.unstuck.submitting') : t('character.services.unstuck.submit')}
                </Button>
              </Card>
            ) : null}

            {resourceOn('accounts-teleport') && serviceAvailable(prices.data, 'TELEPORT') ? (
              <Card>
                <div className="account-form-title">
                  <MapPin aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.teleport.title')}</h3>
                    <p>{t('character.services.teleport.hint', { price: formatServicePrice(prices.data?.TELEPORT) })}</p>
                  </div>
                </div>
                <form className="account-action-form" onSubmit={onTeleport}>
                  <Field>
                    {t('character.services.teleport.field')}
                    <select value={town} onChange={(event) => setTown(event.target.value)} required disabled={!offline}>
                      <option value="">{t('character.services.teleport.placeholder')}</option>
                      {towns.map((item) => (
                        <option key={item.id} value={item.id}>{t(`character.towns.${item.id}`)}</option>
                      ))}
                    </select>
                  </Field>
                  <Button type="submit" disabled={!offline || submitting !== null}>
                    {submitting === 'teleport' ? t('character.services.teleport.submitting') : t('character.services.teleport.submit')}
                  </Button>
                </form>
              </Card>
            ) : null}

            {resourceOn('accounts-appearance') && serviceAvailable(prices.data, 'APPEARANCE') ? (
              <Card>
                <div className="account-form-title">
                  <Scissors aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.appearance.title')}</h3>
                    <p>{t('character.services.appearance.hint', { price: formatServicePrice(prices.data?.APPEARANCE) })}</p>
                  </div>
                </div>
                <form className="account-action-form" onSubmit={onAppearance}>
                  <Field>
                    {t('character.services.appearance.hair')}
                    <select value={hairStyle} onChange={(event) => setHairStyle(Number(event.target.value))} disabled={!offline}>
                      {Array.from({ length: hairMax + 1 }, (_, index) => (
                        <option key={index} value={index}>{t('character.services.appearance.styleOption', { n: index })}</option>
                      ))}
                    </select>
                  </Field>
                  <Field>
                    {t('character.services.appearance.color')}
                    <select value={hairColor} onChange={(event) => setHairColor(Number(event.target.value))} disabled={!offline}>
                      {Array.from({ length: colorMax + 1 }, (_, index) => (
                        <option key={index} value={index}>{t('character.services.appearance.colorOption', { n: index })}</option>
                      ))}
                    </select>
                  </Field>
                  <Field>
                    {t('character.services.appearance.face')}
                    <select value={face} onChange={(event) => setFace(Number(event.target.value))} disabled={!offline}>
                      {Array.from({ length: faceMax + 1 }, (_, index) => (
                        <option key={index} value={index}>{t('character.services.appearance.faceOption', { n: index })}</option>
                      ))}
                    </select>
                  </Field>
                  <Button type="submit" disabled={!offline || submitting !== null}>
                    {submitting === 'appearance' ? t('character.services.appearance.submitting') : t('character.services.appearance.submit')}
                  </Button>
                </form>
              </Card>
            ) : null}

            {resourceOn('accounts-clear-karma') && serviceAvailable(prices.data, 'CLEAR_KARMA') ? (
              <Card>
                <div className="account-form-title">
                  <ShieldOff aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.karma.title')}</h3>
                    <p>{t('character.services.karma.hint', { price: formatServicePrice(prices.data?.CLEAR_KARMA) })}</p>
                  </div>
                </div>
                <p className="muted">{t('character.services.karma.description')}</p>
                <Button type="button" onClick={() => void onClear('karma')} disabled={!offline || submitting !== null}>
                  {submitting === 'karma' ? t('character.services.karma.submitting') : t('character.services.karma.submit')}
                </Button>
              </Card>
            ) : null}

            {resourceOn('accounts-clear-pk') && serviceAvailable(prices.data, 'CLEAR_PK') ? (
              <Card>
                <div className="account-form-title">
                  <Skull aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.pk.title')}</h3>
                    <p>{t('character.services.pk.hint', { price: formatServicePrice(prices.data?.CLEAR_PK) })}</p>
                  </div>
                </div>
                <p className="muted">{t('character.services.pk.description')}</p>
                <Button type="button" onClick={() => void onClear('pk')} disabled={!offline || submitting !== null}>
                  {submitting === 'pk' ? t('character.services.pk.submitting') : t('character.services.pk.submit')}
                </Button>
              </Card>
            ) : null}

            {shortcuts.length ? (
              <Card className="character-shortcuts">
                <div className="account-form-title">
                  <MapPin aria-hidden="true" />
                  <div>
                    <h3>{t('character.services.shortcuts.title')}</h3>
                    <p>{t('character.services.shortcuts.hint')}</p>
                  </div>
                </div>
                <div className="character-shortcut-list">
                  {shortcuts.map(({ code, to, icon: Icon, label }) => (
                    <Link key={code} className="btn ghost" to={to}>
                      <Icon aria-hidden="true" />
                      {t(`character.services.shortcuts.${label}`)}
                    </Link>
                  ))}
                </div>
              </Card>
            ) : null}
          </div>
          </div>
        </div>
      ) : null}
      {char ? <ExtensionSlotOutlet slot="character.aside" /> : null}
      <CharacterItemDetailModal item={selectedItem} onClose={() => setSelectedItem(null)} />
    </div>
  )
}
