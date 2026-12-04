export type ShopOfferImageInput = { image?: File | null }

/** Os dados da oferta usam JSON, com multipart quando há uma imagem nova. */
export function shopOfferBody({ image, ...data }: ShopOfferImageInput & object) {
  if (image) {
    const body = new FormData()
    body.set('data', JSON.stringify(data))
    body.set('image', image)
    return body
  }
  return JSON.stringify(image === null ? { ...data, image } : data)
}
