from apps.server.domain.gateways import ItemModifiers
from common.architecture.exceptions import ValidationDomainError

ENCHANT_MAX = 65535
ARMOR_CATEGORIES = frozenset({"ARMOR", "HELMET", "PANTS", "BOOTS", "GLOVES", "SHIELD"})
OPPOSING_ELEMENTS = (("element_fire", "element_water"), ("element_wind", "element_earth"), ("element_holy", "element_dark"))
UNSUPPORTED_MODIFIERS = "Este servidor não está pronto para entregar itens com augment ou atributos."
INVALID_AUGMENT = "Informe as duas opções de augment ou deixe ambas vazias."
INVALID_ELEMENTS = "Use um elemento em armas ou até três elementos não opostos em armaduras."


def delivery_fields(enchant: int, modifiers: dict | None) -> dict:
    """Serializa as características da entrega, omitindo os padrões dos itens simples."""
    values = {"enchant": enchant} if enchant else {}
    if modifiers:
        values["modifiers"] = modifiers
    return values


def validate_delivery_modifiers(modifiers: ItemModifiers, supported: tuple[str, ...], category: str | None) -> None:
    """Valida a configuração de uma oferta perante o módulo de entrega e a categoria do item."""
    fields = modifiers.nonzero()
    if fields.keys() - set(supported):
        raise ValidationDomainError(UNSUPPORTED_MODIFIERS)
    if bool(modifiers.augment_option_1) != bool(modifiers.augment_option_2):
        raise ValidationDomainError(INVALID_AUGMENT)
    elements = {name for name in fields if name.startswith("element_")}
    if not elements or (category == "WEAPON" and len(elements) == 1):
        return
    if category in ARMOR_CATEGORIES and len(elements) <= 3 and not any(set(pair) <= elements for pair in OPPOSING_ELEMENTS):
        return
    raise ValidationDomainError(INVALID_ELEMENTS)
