import { request } from "../infra/http";
import type { ApiItemDelivery } from "../types";
import { sendJson as send } from "./jsonRequest";
import { shopOfferBody, type ShopOfferImageInput } from "./shopOfferBody";
export type ShopPackage = {
  id: string;
  name: string;
  total_price: string;
  active: boolean;
  image_url?: string | null;
  contents: (ApiItemDelivery & {
    item: string;
    item_id: number;
    name: string;
    quantity: number;
    grant_quantity: number;
  })[];
};
export type Promo = {
  id: string;
  code: string;
  percent: string;
  active: boolean;
  starts_at: string | null;
  ends_at: string | null;
  max_uses: number;
  uses: number;
  supporter: string | null;
};
export type CartLine = {
  id: string;
  kind: string;
  package_id?: string;
  name: string;
  quantity: number;
  unit_price: string;
  line_total: string;
  grants: (ApiItemDelivery & { item_id: number; item_name: string; quantity: number })[];
};
export type Quote = {
  items: CartLine[];
  subtotal: string;
  discount: string;
  total: string;
  bonus_used: string;
  balance_due: string;
  promo_code: string;
  use_bonus: boolean;
};
export type Purchase = {
  id: string;
  total: string;
  subtotal: string;
  discount: string;
  bonus_used: string;
  promo_code: string;
  items: CartLine[];
  created_at: string;
};
export type ExchangeRequest = {
  request_key: string;
  direction: string;
  login: string;
  character_id: number;
  quantity: number;
};
export type Exchange = ExchangeRequest & {
  id: string;
  character_name: string;
  amount: string;
  fee: string;
  status: string;
  message: string;
  created_at: string;
};
export type ExchangeState = {
  enabled: boolean;
  /** Falso quando a equipe desativou "Trazer moedas do jogo". */
  allow_withdraw?: boolean;
  allow_online_delivery: boolean;
  unavailable_reason: string;
  coin: {
    name: string;
    /** Enviado só para a equipe. */
    item_id?: number;
    game_units_per_coin: string;
    withdraw_fee_percent: string;
  } | null;
  history: Exchange[];
};
export const commerceApi = {
  packages: () => request<ShopPackage[]>("/shared/shop/commerce/packages/"),
  quote: () => request<Quote>("/shared/shop/commerce/quote/"),
  options: (data: { promo_code?: string; use_bonus?: boolean }) =>
    send<Quote>("/shared/shop/commerce/options/", data),
  packageQuantity: (package_id: string, quantity: number) =>
    send<Quote>("/shared/shop/commerce/packages/", { package_id, quantity }),
  purchases: () => request<Purchase[]>("/shared/shop/commerce/purchases/"),
  checkout: (request_key: string) =>
    send<{ purchase_id: string; total: string }>("/shared/shop/checkout/", {
      request_key,
    }),
  staffPackages: () => request<ShopPackage[]>("/staff/commerce/packages/"),
  staffPromos: () => request<Promo[]>("/staff/commerce/promos/"),
  save: (section: string, data: unknown, id?: string) => {
    const path = `/staff/commerce/${section}/${id ? `${id}/` : ""}`;
    const method = id ? "PATCH" : "POST";
    return section === "packages" && data && typeof data === "object"
      ? request(path, { method, body: shopOfferBody(data as ShopOfferImageInput) })
      : send(path, data, method);
  },
  remove: (section: 'packages' | 'promos', id: string) =>
    request<{ deleted: boolean }>(`/staff/commerce/${section}/${id}/`, { method: 'DELETE' }),
  exchangeState: () => request<ExchangeState>("/shared/wallet/game-exchange/"),
  exchange: (data: ExchangeRequest) =>
    send<Exchange>("/shared/wallet/game-exchange/", data),
};
