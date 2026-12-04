import json
from uuid import uuid4

from rest_framework import serializers

from common.images import sanitize_uploaded_image


class ShopImageSerializer(serializers.Serializer):
    """Aceita uma imagem de oferta e permite removê-la com null."""

    image = serializers.ImageField(required=False, allow_null=True, write_only=True)

    def validate_image(self, image):
        return sanitize_uploaded_image(image, filename=f"{uuid4().hex}.png")


def offer_payload(request):
    """Recebe os mesmos dados da oferta em JSON ou em multipart com uma imagem."""
    if not request.FILES:
        return request.data
    try:
        data = json.loads(request.data.get("data", ""))
        if not isinstance(data, dict):
            raise TypeError
    except (ValueError, TypeError):
        raise serializers.ValidationError({"data": serializers.JSONField().error_messages["invalid"]}) from None
    if "image" not in request.FILES:
        raise serializers.ValidationError({"image": serializers.ImageField().error_messages["required"]})
    return {**data, "image": request.FILES["image"]}
