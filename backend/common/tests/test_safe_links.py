import pytest

from common.safe_links import is_safe_link


@pytest.mark.parametrize("value", ["", None, "/panel", "/news/abertura?x=1", "https://example.com/a", "  /painel  "])
def test_accepts_internal_paths_and_https(value):
    assert is_safe_link(value)


@pytest.mark.parametrize(
    "value",
    [
        "javascript:alert(1)",
        "JAVASCRIPT:alert(1)",
        "data:text/html,x",
        "http://example.com",
        "//evil.example",
        "/\\evil.example",
        "https://",
        "https://exa mple.com",
        "java\tscript:alert(1)",
        "pagina-sem-barra",
    ],
)
def test_rejects_unsafe_destinations(value):
    assert not is_safe_link(value)
