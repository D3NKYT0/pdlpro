"""Explicit response adapter for APIs that expose current L2 items.

Does not mutate persistent labels, commercial values, quantities, or IDs. Historical
observation endpoints intentionally do not inherit this adapter.
"""
from apps.server.domain.item_catalog import IItemCatalog
from common.views import InjectedAPIView


def with_item_metadata(value, catalog: IItemCatalog, *, preserve_names: bool = False):
    """Acrescenta metadados do catálogo a cada linha com ``item_id``.

    Com ``preserve_names=True`` os rótulos salvos (``name``/``item_name``) são mantidos e o nome do
    catálogo só preenche os que estiverem vazios; usado onde o staff define um nome próprio.
    """
    if isinstance(value, (list, tuple)):
        return [with_item_metadata(row, catalog, preserve_names=preserve_names) for row in value]
    if not isinstance(value, dict):
        return value
    result = {key: with_item_metadata(row, catalog, preserve_names=preserve_names) for key, row in value.items()}
    item_id = result.get("item_id", result.get("coin_id"))
    # UUIDs here can be shop product IDs, never L2 IDs. Booleans are not IDs.
    if type(item_id) not in (int, str) or not str(item_id).isascii() or not str(item_id).isdigit():
        return result
    if not 0 < int(item_id) <= 2147483647:
        return result
    metadata = catalog.metadata(int(item_id))
    result["item_metadata"] = metadata
    result["icon_url"] = metadata["icon_url"]
    for key in ("name", "item_name"):
        if key in result and not (preserve_names and str(result[key] or "").strip()):
            result[key] = metadata["name"]
    return result


class ItemCatalogAPIView(InjectedAPIView):
    """Base de resposta HTTP que acrescenta metadados do catálogo aos itens retornados.

    Defina ``preserve_item_names = True`` na view para manter os nomes salvos (ex.: nome de
    catálogo da loja) em vez de trocá-los pelo nome do item no jogo.
    """

    preserve_item_names = False

    def finalize_response(self, request, response, *args, **kwargs):
        if 200 <= response.status_code < 300 and hasattr(response, "data"):
            response.data = with_item_metadata(
                response.data, self.resolve(IItemCatalog), preserve_names=self.preserve_item_names
            )
        return super().finalize_response(request, response, *args, **kwargs)
