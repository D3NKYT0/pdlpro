from rest_framework import serializers

from apps.server.domain.gateways import ItemModifiers
from apps.server.domain.item_delivery import ENCHANT_MAX


class ItemModifiersSerializer(serializers.Serializer):
    """Valores de augment e atributos elementais aceitos pelas filas de entrega."""

    augment_option_1 = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    augment_option_2 = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    element_fire = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    element_water = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    element_wind = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    element_earth = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    element_holy = serializers.IntegerField(min_value=0, max_value=65535, default=0)
    element_dark = serializers.IntegerField(min_value=0, max_value=65535, default=0)


class ItemDeliverySerializer(serializers.Serializer):
    """Valida valores de entrega informados na configuração de produtos da loja."""

    enchant = serializers.IntegerField(min_value=0, max_value=ENCHANT_MAX, required=False)
    modifiers = ItemModifiersSerializer(required=False)


def modifiers_from(data: dict) -> ItemModifiers:
    return ItemModifiers.from_mapping(data.get("modifiers"))
