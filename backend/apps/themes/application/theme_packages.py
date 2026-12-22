from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO

from django.conf import settings

from apps.themes.application.template_catalog import (
    fallback_presentation,
    home_sections_for,
    is_supported_renderer,
    resolve_renderer,
)
from apps.themes.application.theme_locales import (
    LOCALE_LANGS,
    LOCALES_DIR,
    allowed_theme_json_names,
    resolve_locale_files,
)
from apps.themes.application.theme_metadata import (
    METADATA_FILENAME,
    empty_theme_metadata,
    parse_theme_metadata,
)
from apps.themes.domain.repositories import IThemePackageRepository
from common.architecture.base import UnitOfWork
from common.architecture.exceptions import (
    ConflictError,
    EntityNotFoundError,
    ValidationDomainError,
)

MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_FILES = 256
MAX_FILE_BYTES = 16 * 1024 * 1024
ALLOWED_SUFFIXES = {
    ".css", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".mp4", ".mp3",
    ".woff", ".woff2", ".ttf", ".otf", ".ico", ".json",
}
SLUG_RE = re.compile(r"^[a-z][a-z0-9-]{1,63}$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?$")
CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)
FORBIDDEN_CSS_RE = re.compile(
    r"@import|expression\s*\(|javascript\s*:|behavior\s*:|-moz-binding|data\s*:",
    re.IGNORECASE,
)


def _themes_root() -> Path:
    root = (Path(settings.MEDIA_ROOT) / "themes").resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _chmod_public(path: Path) -> None:
    try:
        if path.is_dir():
            path.chmod(0o755)
        elif path.is_file():
            path.chmod(0o644)
    except OSError:
        return


def _publish_nginx_readable(tree: Path) -> None:
    """O Nginx do web lê o volume com outro uid; 0700/0600 vira 403 em /media/."""

    media_root = Path(settings.MEDIA_ROOT).resolve()
    for current in [tree, *tree.rglob("*")]:
        _chmod_public(current)
    for ancestor in tree.parents:
        _chmod_public(ancestor)
        if ancestor == media_root:
            break


def _safe_member_name(raw_name: str) -> str:
    normalized = raw_name.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        not normalized
        or "\x00" in normalized
        or normalized.startswith("/")
        or re.match(r"^[A-Za-z]:", normalized)
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise ValidationDomainError("O ZIP contém um caminho de arquivo inválido.")
    return path.as_posix()


def _read_manifest(files: dict[str, bytes]) -> dict:
    raw = files.get("theme.json")
    if raw is None:
        raise ValidationDomainError("O pacote precisa conter theme.json na raiz.")
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValidationDomainError("theme.json não contém JSON UTF-8 válido.") from None
    if not isinstance(manifest, dict):
        raise ValidationDomainError("theme.json precisa conter um objeto JSON.")

    allowed = {
        "schemaVersion", "pdlVersion", "id", "name", "version", "author",
        "description", "entrypoint", "assets", "presentation", "layout",
        "metadata", "locales", "pages",
    }
    unknown = sorted(set(manifest) - allowed)
    if unknown:
        raise ValidationDomainError(
            "theme.json contém propriedades desconhecidas.", details={"properties": unknown}
        )
    required = {"schemaVersion", "pdlVersion", "id", "name", "version", "entrypoint", "assets"}
    missing = sorted(required - set(manifest))
    if missing:
        raise ValidationDomainError(
            "theme.json não contém todos os campos obrigatórios.", details={"fields": missing}
        )
    if manifest["schemaVersion"] != 1 or manifest["pdlVersion"] != 2:
        raise ValidationDomainError("O tema não é compatível com o PDL 2.0.")
    if not isinstance(manifest["id"], str) or not SLUG_RE.fullmatch(manifest["id"]):
        raise ValidationDomainError("O identificador do tema é inválido.")
    if manifest["id"] == "default":
        raise ValidationDomainError("O tema default é reservado e não pode ser substituído.")
    if not isinstance(manifest["version"], str) or not VERSION_RE.fullmatch(manifest["version"]):
        raise ValidationDomainError("A versão deve usar SemVer, por exemplo 1.0.0.")
    for field, limit in (("name", 120), ("author", 120), ("description", 500)):
        value = manifest.get(field, "")
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            if field in {"author", "description"} and value == "":
                continue
            raise ValidationDomainError(f"O campo {field} do manifesto é inválido.")
    if not isinstance(manifest["assets"], dict):
        raise ValidationDomainError("assets precisa ser um objeto de caminhos lógicos.")
    if "presentation" in manifest:
        _validate_presentation(manifest["presentation"], manifest["assets"])
    if "layout" in manifest:
        _validate_layout(manifest["layout"], manifest["assets"])
    if "pages" in manifest:
        _validate_pages(manifest["pages"], manifest["assets"])
    if "metadata" in manifest:
        pointer = manifest["metadata"]
        if not isinstance(pointer, str) or _safe_member_name(pointer) != METADATA_FILENAME:
            raise ValidationDomainError(
                "metadata precisa apontar para metadados.json na raiz do pacote."
            )
    return manifest


def _object(value, label: str, required: set[str], optional: set[str] | None = None) -> dict:
    if not isinstance(value, dict):
        raise ValidationDomainError(f"{label} precisa ser um objeto.")
    allowed = required | (optional or set())
    unknown = sorted(set(value) - allowed)
    missing = sorted(required - set(value))
    if unknown or missing:
        raise ValidationDomainError(
            f"{label} não respeita o contrato do renderer.",
            details={"unknown": unknown, "missing": missing},
        )
    return value


def _text(value, label: str, *, limit: int = 240) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValidationDomainError(f"{label} contém um texto inválido.")
    return value


def _route(value, label: str) -> str:
    route = _text(value, label, limit=160)
    if not route.startswith("/") or route.startswith("//") or "\\" in route:
        raise ValidationDomainError(f"{label} precisa ser uma rota interna do PDL.")
    return route


def _int_range(value, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationDomainError(f"{label} precisa ser um inteiro.")
    if value < minimum or value > maximum:
        raise ValidationDomainError(f"{label} precisa estar entre {minimum} e {maximum}.")
    return value


STAT_KINDS = ("online", "chronicle", "rates", "status", "custom")
PANEL_DENSITIES = ("compact", "comfortable", "spacious")


def _validate_layout(value, assets: dict) -> None:
    """Valida knobs estruturais injetados como CSS variables pelo frontend."""

    layout = _object(value, "layout", set(), {"panel", "public", "surfaces"})
    if "panel" in layout:
        panel = _object(
            layout["panel"], "layout.panel", set(), {"sidebarWidth", "density", "radius"},
        )
        if "sidebarWidth" in panel:
            _int_range(panel["sidebarWidth"], "layout.panel.sidebarWidth", 200, 360)
        if "density" in panel and panel["density"] not in PANEL_DENSITIES:
            raise ValidationDomainError("layout.panel.density precisa ser compact, comfortable ou spacious.")
        if "radius" in panel:
            _int_range(panel["radius"], "layout.panel.radius", 0, 24)
    if "public" in layout:
        public = _object(
            layout["public"], "layout.public", set(), {"headerHeight", "containerWidth"},
        )
        if "headerHeight" in public:
            _int_range(public["headerHeight"], "layout.public.headerHeight", 48, 160)
        if "containerWidth" in public:
            _int_range(public["containerWidth"], "layout.public.containerWidth", 720, 1600)
    if "surfaces" in layout:
        surfaces = _object(
            layout["surfaces"], "layout.surfaces", set(),
            {"buttonPrimary", "buttonSecondary", "buttonTab"},
        )
        for key in ("buttonPrimary", "buttonSecondary", "buttonTab"):
            if key not in surfaces:
                continue
            asset = _text(surfaces[key], f"layout.surfaces.{key}", limit=160)
            if asset not in assets:
                raise ValidationDomainError(
                    f"layout.surfaces.{key} precisa declarar o asset em assets.",
                )


def _validate_presentation(value, assets: dict) -> None:
    """Valida a experiência declarativa executada pelos renderers confiáveis do frontend."""

    presentation = _object(
        value, "presentation", {"renderer", "navigation", "home", "footer"}, {"shells"}
    )
    renderer = presentation["renderer"]
    if not is_supported_renderer(renderer):
        raise ValidationDomainError("O renderer solicitado pelo tema não é suportado.")

    navigation = presentation["navigation"]
    if not isinstance(navigation, list) or not 1 <= len(navigation) <= 12:
        raise ValidationDomainError("presentation.navigation precisa ter entre 1 e 12 links.")
    for index, raw_link in enumerate(navigation):
        link = _object(raw_link, f"navigation[{index}]", {"label", "to"})
        _text(link["label"], f"navigation[{index}].label", limit=40)
        _route(link["to"], f"navigation[{index}].to")

    home = _object(
        presentation["home"], "presentation.home",
        {"hero", "features", "ranking", "cta", "news"},
        {"sections", "stats", "pillars"},
    )
    hero = _object(
        home["hero"], "presentation.home.hero",
        {"title", "description", "countdownLabel", "countdownAt", "actionLabel", "actionTo"},
        {"kicker", "subtitle", "secondaryLabel", "secondaryTo"},
    )
    for key in ("title", "description", "countdownLabel", "actionLabel"):
        _text(hero[key], f"presentation.home.hero.{key}", limit=500 if key == "description" else 120)
    for key in ("kicker", "subtitle", "secondaryLabel"):
        if key in hero:
            _text(hero[key], f"presentation.home.hero.{key}", limit=160)
    _route(hero["actionTo"], "presentation.home.hero.actionTo")
    if "secondaryLabel" in hero or "secondaryTo" in hero:
        if "secondaryLabel" not in hero or "secondaryTo" not in hero:
            raise ValidationDomainError(
                "presentation.home.hero.secondaryLabel e secondaryTo precisam ser declarados juntos."
            )
        _route(hero["secondaryTo"], "presentation.home.hero.secondaryTo")
    try:
        datetime.fromisoformat(_text(hero["countdownAt"], "presentation.home.hero.countdownAt"))
    except ValueError:
        raise ValidationDomainError("presentation.home.hero.countdownAt precisa usar data ISO 8601.") from None
    if "stats" in home:
        _validate_home_stats(home["stats"])
    if "pillars" in home:
        _validate_home_pillars(home["pillars"])

    features = _object(
        home["features"], "presentation.home.features",
        {"title", "subtitle", "actionLabel", "actionTo", "items"},
    )
    for key in ("title", "subtitle", "actionLabel"):
        _text(features[key], f"presentation.home.features.{key}")
    _route(features["actionTo"], "presentation.home.features.actionTo")
    items = features["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 12:
        raise ValidationDomainError("presentation.home.features.items precisa ter entre 1 e 12 itens.")
    for index, raw_item in enumerate(items):
        item = _object(raw_item, f"features.items[{index}]", {"title", "description", "asset"})
        _text(item["title"], f"features.items[{index}].title", limit=100)
        _text(item["description"], f"features.items[{index}].description", limit=500)
        asset = _text(item["asset"], f"features.items[{index}].asset", limit=160)
        if asset not in assets:
            raise ValidationDomainError("Um recurso visual da apresentação não foi declarado em assets.")

    ranking = _object(
        home["ranking"], "presentation.home.ranking",
        {"title", "subtitle", "actionLabel", "actionTo", "tabs"},
    )
    for key in ("title", "subtitle", "actionLabel"):
        _text(ranking[key], f"presentation.home.ranking.{key}")
    _route(ranking["actionTo"], "presentation.home.ranking.actionTo")
    tabs = ranking["tabs"]
    allowed_rankings = {"pvp", "pk", "clans", "level", "adena", "online"}
    if not isinstance(tabs, list) or not 1 <= len(tabs) <= 8:
        raise ValidationDomainError("presentation.home.ranking.tabs precisa ter entre 1 e 8 abas.")
    for index, raw_tab in enumerate(tabs):
        tab = _object(raw_tab, f"ranking.tabs[{index}]", {"id", "label", "kind"})
        if not isinstance(tab["id"], str) or not SLUG_RE.fullmatch(tab["id"]):
            raise ValidationDomainError("Uma aba do ranking possui identificador inválido.")
        _text(tab["label"], f"ranking.tabs[{index}].label", limit=40)
        if tab["kind"] not in allowed_rankings:
            raise ValidationDomainError("Uma aba solicita um ranking não permitido.")

    for section_name in ("cta", "news"):
        section = home[section_name]
        if section_name == "cta":
            section = _object(section, "presentation.home.cta", {"title", "description", "actionLabel", "actionTo"})
            _text(section["description"], "presentation.home.cta.description", limit=500)
            _text(section["actionLabel"], "presentation.home.cta.actionLabel", limit=80)
            _route(section["actionTo"], "presentation.home.cta.actionTo")
        else:
            section = _object(section, "presentation.home.news", {"title"})
        _text(section["title"], f"presentation.home.{section_name}.title", limit=120)

    if "sections" in home:
        allowed_sections = home_sections_for(renderer)
        sections = home["sections"]
        if not isinstance(sections, list) or not sections:
            raise ValidationDomainError("presentation.home.sections precisa ser uma lista não vazia.")
        if len(sections) > len(allowed_sections):
            raise ValidationDomainError("presentation.home.sections possui entradas demais.")
        seen: set[str] = set()
        for index, name in enumerate(sections):
            if name not in allowed_sections:
                raise ValidationDomainError(
                    f"presentation.home.sections[{index}] precisa ser uma seção conhecida.",
                )
            if name in seen:
                raise ValidationDomainError("presentation.home.sections não pode repetir seções.")
            seen.add(name)

    footer = _object(presentation["footer"], "presentation.footer", {"tagline", "copyright"})
    _text(footer["tagline"], "presentation.footer.tagline", limit=300)
    _text(footer["copyright"], "presentation.footer.copyright", limit=200)

    if "shells" in presentation:
        shells = _object(presentation["shells"], "presentation.shells", {"auth", "panel", "admin"})
        for shell_name in ("auth", "panel", "admin"):
            shell = _object(
                shells[shell_name], f"presentation.shells.{shell_name}", {"kicker", "brand"}
            )
            _text(shell["kicker"], f"presentation.shells.{shell_name}.kicker", limit=80)
            _text(shell["brand"], f"presentation.shells.{shell_name}.brand", limit=80)


INFO_STYLES = ("classic", "guide")
INFO_GUIDE_ICONS = ("compass", "sparkles", "swords", "trophy", "coins", "shield", "book", "crown")
COMING_SOON_STYLES = ("classic", "memories")
COMING_SOON_PLACEMENTS = ("page", "home")
COUNTDOWN_PRECISIONS = ("days", "hours", "mins", "secs")
SITE_NAV_ITEMS = ("info", "rankings", "stores", "wiki", "news", "roadmap", "faq")
CLASSIC_HOME_SECTIONS = ("features", "wiki", "clans", "rankings", "trailer", "community")
CLASSIC_RANKING_TABS = ("pvp", "pk", "adena", "clans", "level", "olympiad")
HTTPS_LINK_RE = re.compile(r"^https://[A-Za-z0-9.-]+(?::\d{2,5})?(?:/[^\s\\<>\"']*)?$")
ITEM_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")
FOCUS_RE = re.compile(r"^\d{1,3}% \d{1,3}%$")
TIME_ZONE_RE = re.compile(r"^[A-Za-z]+(?:/[A-Za-z0-9_+-]+){0,2}$")


def _declared_asset(value, label: str, assets: dict) -> str:
    asset = _text(value, label, limit=160)
    if asset not in assets:
        raise ValidationDomainError(f"{label} precisa declarar o asset em assets.")
    return asset


def _validate_pages(value, assets: dict) -> None:
    """Estilos opcionais por página, independentes do renderer da home."""

    pages = _object(value, "pages", set(), {"info", "comingSoon", "home", "site"})
    if "site" in pages:
        _validate_site_chrome(pages["site"], assets)
    if "home" in pages:
        _validate_classic_home(pages["home"], assets)
    if "info" in pages:
        _validate_info_style(pages["info"], assets)
    if "comingSoon" in pages:
        _validate_coming_soon_style(pages["comingSoon"], assets)


def _theme_link(value, label: str) -> str:
    """Rota interna do PDL ou endereço `https://` (sem outros esquemas)."""

    link = _text(value, label, limit=300)
    if link.startswith("https://"):
        if not HTTPS_LINK_RE.fullmatch(link):
            raise ValidationDomainError(f"{label} precisa ser uma rota interna ou um endereço https válido.")
        return link
    return _route(link, label)


def _unique_choices(value, label: str, choices: tuple[str, ...]) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= len(choices):
        raise ValidationDomainError(f"{label} precisa ser uma lista de 1 a {len(choices)} itens.")
    if any(not isinstance(item, str) or item not in choices for item in value) or len(set(value)) != len(value):
        raise ValidationDomainError(f"{label} aceita apenas, sem repetir: {', '.join(choices)}.")
    return value


def _link_items(
    value, label: str, assets: dict, *, minimum: int, maximum: int = 3, with_asset: bool = False,
) -> None:
    """Lista curta de links `{ id, to[, asset] }` com ids em slug, sem repetir."""

    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise ValidationDomainError(f"{label} precisa ter entre {minimum} e {maximum} itens.")
    seen: set[str] = set()
    for index, raw in enumerate(value):
        item_label = f"{label}[{index}]"
        item = _object(raw, item_label, {"id", "to", "asset"} if with_asset else {"id", "to"})
        if not isinstance(item["id"], str) or not SLUG_RE.fullmatch(item["id"]) or item["id"] in seen:
            raise ValidationDomainError(f"{item_label}.id é inválido ou repetido.")
        seen.add(item["id"])
        _theme_link(item["to"], f"{item_label}.to")
        if with_asset:
            _declared_asset(item["asset"], f"{item_label}.asset", assets)


def _validate_site_chrome(value, assets: dict) -> None:
    """Menu, faixa de aviso e redes do rodapé do site público clássico (`pages.site`)."""

    site = _object(value, "pages.site", set(), {"nav", "notice", "footer"})
    if "nav" in site:
        nav = _object(site["nav"], "pages.site.nav", set(), {"hide", "extra"})
        if "hide" in nav:
            _unique_choices(nav["hide"], "pages.site.nav.hide", SITE_NAV_ITEMS)
        if "extra" in nav:
            _link_items(nav["extra"], "pages.site.nav.extra", assets, minimum=0, maximum=4)
    if "notice" in site:
        notice = _object(site["notice"], "pages.site.notice", {"id"}, {"to", "until"})
        if not isinstance(notice["id"], str) or not SLUG_RE.fullmatch(notice["id"]):
            raise ValidationDomainError("pages.site.notice.id é inválido.")
        if "to" in notice:
            _theme_link(notice["to"], "pages.site.notice.to")
        if "until" in notice:
            until = _text(notice["until"], "pages.site.notice.until", limit=40)
            try:
                parsed = datetime.fromisoformat(until)
            except ValueError:
                parsed = None
            if parsed is None or parsed.tzinfo is None:
                raise ValidationDomainError("pages.site.notice.until precisa ser data ISO com fuso (2027-03-06T21:00:00Z).")
    if "footer" in site:
        footer = _object(site["footer"], "pages.site.footer", set(), {"socials"})
        if "socials" in footer and not isinstance(footer["socials"], bool):
            raise ValidationDomainError("pages.site.footer.socials precisa ser true ou false.")


def _validate_classic_home(value, assets: dict) -> None:
    """Ajustes da home clássica: botões, destaques, ordem das seções e abas do ranking.

    Os textos ficam nos locales do pacote (`public.homeClassic.*`); aqui só a estrutura.
    """

    home = _object(value, "pages.home", set(), {"hero", "actions", "features", "sections", "rankingTabs"})
    if "hero" in home:
        hero = _object(home["hero"], "pages.home.hero", set(), {"emblem", "align"})
        if "emblem" in hero and not isinstance(hero["emblem"], bool):
            raise ValidationDomainError("pages.home.hero.emblem precisa ser true ou false.")
        if "align" in hero and hero["align"] not in ("center", "start"):
            raise ValidationDomainError("pages.home.hero.align precisa ser center ou start.")
    if "actions" in home:
        _link_items(home["actions"], "pages.home.actions", assets, minimum=1)
    if "features" in home:
        _link_items(home["features"], "pages.home.features", assets, minimum=1, with_asset=True)
    if "sections" in home:
        _unique_choices(home["sections"], "pages.home.sections", CLASSIC_HOME_SECTIONS)
    if "rankingTabs" in home:
        _unique_choices(home["rankingTabs"], "pages.home.rankingTabs", CLASSIC_RANKING_TABS)


def _validate_info_style(value, assets: dict) -> None:
    """Estilo opcional da /info; `guide` exige categorias com linhas de ids estáveis."""

    info = _object(value, "pages.info", {"style"}, {"heroImage", "categories"})
    if info["style"] not in INFO_STYLES:
        raise ValidationDomainError("pages.info.style precisa ser classic ou guide.")
    if "heroImage" in info:
        _declared_asset(info["heroImage"], "pages.info.heroImage", assets)
    if info["style"] != "guide":
        return
    categories = info.get("categories")
    if not isinstance(categories, list) or not 1 <= len(categories) <= 8:
        raise ValidationDomainError("pages.info.categories precisa ter entre 1 e 8 categorias.")
    seen_ids: set[str] = set()
    seen_aliases: set[str] = set()
    for index, raw in enumerate(categories):
        label = f"pages.info.categories[{index}]"
        category = _object(raw, label, {"id", "icon", "items"}, {"aliases"})
        if not isinstance(category["id"], str) or not SLUG_RE.fullmatch(category["id"]):
            raise ValidationDomainError(f"{label}.id é inválido.")
        if category["id"] in seen_ids:
            raise ValidationDomainError("pages.info.categories não pode repetir ids.")
        seen_ids.add(category["id"])
        if category["icon"] not in INFO_GUIDE_ICONS:
            raise ValidationDomainError(f"{label}.icon não é um ícone permitido.")
        items = category["items"]
        if not isinstance(items, list) or not 1 <= len(items) <= 12:
            raise ValidationDomainError(f"{label}.items precisa ter entre 1 e 12 linhas.")
        if any(not isinstance(item, str) or not ITEM_ID_RE.fullmatch(item) for item in items):
            raise ValidationDomainError(f"{label}.items contém um id inválido.")
        if len(set(items)) != len(items):
            raise ValidationDomainError(f"{label}.items não pode repetir ids.")
        aliases = category.get("aliases", [])
        if not isinstance(aliases, list) or len(aliases) > 4:
            raise ValidationDomainError(f"{label}.aliases precisa ser uma lista de até 4 âncoras.")
        for alias in aliases:
            if not isinstance(alias, str) or not SLUG_RE.fullmatch(alias) or alias in seen_aliases:
                raise ValidationDomainError(f"{label}.aliases contém uma âncora inválida ou repetida.")
            seen_aliases.add(alias)
    if seen_ids & seen_aliases:
        raise ValidationDomainError("pages.info.categories mistura ids e aliases iguais.")


def _validate_coming_soon_style(value, assets: dict) -> None:
    """Estilo opcional da Coming Soon; `memories` exige a lista de cenas da galeria.

    `placement: home` troca a página de Coming Soon em `/` pela home com a contagem
    da abertura (home clássica); omitido ou `page` mantém a página dedicada.
    """

    coming_soon = _object(
        value, "pages.comingSoon", {"style"},
        {"scenes", "timeZone", "background", "music", "autoplay", "placement", "actions", "precision", "openBannerHours"},
    )
    if coming_soon["style"] not in COMING_SOON_STYLES:
        raise ValidationDomainError("pages.comingSoon.style precisa ser classic ou memories.")
    if "timeZone" in coming_soon:
        zone = _text(coming_soon["timeZone"], "pages.comingSoon.timeZone", limit=64)
        if not TIME_ZONE_RE.fullmatch(zone):
            raise ValidationDomainError("pages.comingSoon.timeZone precisa ser um fuso IANA.")
    if "placement" in coming_soon and coming_soon["placement"] not in COMING_SOON_PLACEMENTS:
        raise ValidationDomainError("pages.comingSoon.placement precisa ser page ou home.")
    if "actions" in coming_soon:
        _link_items(coming_soon["actions"], "pages.comingSoon.actions", assets, minimum=0)
    if "precision" in coming_soon and coming_soon["precision"] not in COUNTDOWN_PRECISIONS:
        raise ValidationDomainError("pages.comingSoon.precision precisa ser days, hours, mins ou secs.")
    if "openBannerHours" in coming_soon:
        _int_range(coming_soon["openBannerHours"], "pages.comingSoon.openBannerHours", 0, 72)
    if "autoplay" in coming_soon and coming_soon["autoplay"] not in ("respect-motion", "always"):
        raise ValidationDomainError("pages.comingSoon.autoplay precisa ser respect-motion ou always.")
    if "background" in coming_soon:
        _declared_asset(coming_soon["background"], "pages.comingSoon.background", assets)
    if "music" in coming_soon:
        music = _declared_asset(coming_soon["music"], "pages.comingSoon.music", assets)
        if not str(assets[music]).lower().endswith(".mp3"):
            raise ValidationDomainError("pages.comingSoon.music precisa apontar para um arquivo .mp3.")
    if coming_soon["style"] != "memories":
        return
    scenes = coming_soon.get("scenes")
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 12:
        raise ValidationDomainError("pages.comingSoon.scenes precisa ter entre 1 e 12 cenas.")
    seen: set[str] = set()
    for index, raw in enumerate(scenes):
        label = f"pages.comingSoon.scenes[{index}]"
        scene = _object(raw, label, {"id", "asset"}, {"focus"})
        if not isinstance(scene["id"], str) or not SLUG_RE.fullmatch(scene["id"]) or scene["id"] in seen:
            raise ValidationDomainError(f"{label}.id é inválido ou repetido.")
        seen.add(scene["id"])
        _declared_asset(scene["asset"], f"{label}.asset", assets)
        if "focus" in scene:
            focus = _text(scene["focus"], f"{label}.focus", limit=16)
            if not FOCUS_RE.fullmatch(focus) or any(int(part[:-1]) > 100 for part in focus.split()):
                raise ValidationDomainError(f"{label}.focus precisa usar o formato '50% 45%'.")


def _validate_home_stats(value) -> None:
    stats = _object(value, "presentation.home.stats", {"items"})
    items = stats["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 8:
        raise ValidationDomainError("presentation.home.stats.items precisa ter entre 1 e 8 itens.")
    for index, raw_item in enumerate(items):
        item = _object(
            raw_item, f"stats.items[{index}]", {"id", "label", "kind"}, {"value"},
        )
        if not isinstance(item["id"], str) or not SLUG_RE.fullmatch(item["id"]):
            raise ValidationDomainError("Um item de stats possui identificador inválido.")
        _text(item["label"], f"stats.items[{index}].label", limit=40)
        if item["kind"] not in STAT_KINDS:
            raise ValidationDomainError("Um item de stats solicita um tipo não permitido.")
        if item["kind"] == "custom" and "value" not in item:
            raise ValidationDomainError("stats.items com kind custom precisa declarar value.")
        if "value" in item:
            _text(item["value"], f"stats.items[{index}].value", limit=40)


def _validate_home_pillars(value) -> None:
    pillars = _object(value, "presentation.home.pillars", {"items"}, {"title"})
    if "title" in pillars:
        _text(pillars["title"], "presentation.home.pillars.title", limit=120)
    items = pillars["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 8:
        raise ValidationDomainError("presentation.home.pillars.items precisa ter entre 1 e 8 itens.")
    for index, raw_item in enumerate(items):
        item = _object(raw_item, f"pillars.items[{index}]", {"title", "description"})
        _text(item["title"], f"pillars.items[{index}].title", limit=80)
        _text(item["description"], f"pillars.items[{index}].description", limit=240)


def _validate_css(path: str, content: bytes, available: set[str]) -> None:
    try:
        css = content.decode("utf-8")
    except UnicodeDecodeError:
        raise ValidationDomainError(f"{path} precisa estar codificado em UTF-8.") from None
    if FORBIDDEN_CSS_RE.search(css):
        raise ValidationDomainError(f"{path} contém uma construção CSS não permitida.")
    parent = PurePosixPath(path).parent
    for match in CSS_URL_RE.finditer(css):
        target = match.group(2).strip()
        if not target or target.startswith("#"):
            continue
        if ":" in target or target.startswith("//") or "?" in target or "#" in target:
            raise ValidationDomainError(f"{path} referencia um recurso externo ou inválido.")
        resolved = PurePosixPath(parent, target)
        if ".." in resolved.parts:
            raise ValidationDomainError(f"{path} tenta acessar um recurso fora do pacote.")
        if resolved.as_posix() not in available:
            raise ValidationDomainError(
                f"{path} referencia um arquivo ausente.", details={"asset": target}
            )


def _validate_package(archive: bytes) -> tuple[dict, dict[str, bytes]]:
    try:
        from io import BytesIO
        zip_file = zipfile.ZipFile(BytesIO(archive))
    except (zipfile.BadZipFile, OSError):
        raise ValidationDomainError("O arquivo enviado não é um ZIP válido.") from None

    files: dict[str, bytes] = {}
    total = 0
    infos = zip_file.infolist()
    if len(infos) > MAX_FILES:
        raise ValidationDomainError(f"O pacote pode conter no máximo {MAX_FILES} arquivos.")
    for info in infos:
        name = _safe_member_name(info.filename.rstrip("/"))
        if info.is_dir():
            continue
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValidationDomainError("Links simbólicos não são permitidos no pacote.")
        if name in files:
            raise ValidationDomainError("O ZIP contém nomes de arquivo duplicados.")
        suffix = PurePosixPath(name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise ValidationDomainError(
                "O pacote contém um tipo de arquivo não permitido.", details={"file": name}
            )
        if suffix == ".json" and name not in allowed_theme_json_names():
            raise ValidationDomainError(
                "Somente theme.json, metadados.json e locales/{pt,en,es}.json podem usar o formato JSON.",
                details={"file": name},
            )
        if info.file_size > MAX_FILE_BYTES:
            raise ValidationDomainError(f"O arquivo {name} excede o limite individual.")
        total += info.file_size
        if total > MAX_EXPANDED_BYTES:
            raise ValidationDomainError("O conteúdo descompactado excede 64 MB.")
        if info.compress_size and info.file_size / info.compress_size > 200:
            raise ValidationDomainError("O pacote contém uma taxa de compressão suspeita.")
        files[name] = zip_file.read(info)
    zip_file.close()

    manifest = _read_manifest(files)
    entrypoint = _safe_member_name(str(manifest["entrypoint"]))
    if not entrypoint.endswith(".css") or entrypoint not in files:
        raise ValidationDomainError("O entrypoint CSS declarado não existe no pacote.")
    if "metadata" in manifest:
        if METADATA_FILENAME not in files:
            raise ValidationDomainError("O manifesto aponta para metadados.json, mas o arquivo não está no pacote.")
        parse_theme_metadata(files[METADATA_FILENAME], manifest["assets"])
    elif METADATA_FILENAME in files:
        raise ValidationDomainError("metadados.json só pode entrar no pacote quando theme.json aponta para ele.")
    resolve_locale_files(manifest, files)
    for logical_name, asset_path in manifest["assets"].items():
        if not isinstance(logical_name, str) or not logical_name or not isinstance(asset_path, str):
            raise ValidationDomainError("O mapa de assets contém uma entrada inválida.")
        safe_asset = _safe_member_name(asset_path)
        if safe_asset not in files or safe_asset == "theme.json":
            raise ValidationDomainError(
                "O manifesto referencia um asset ausente.", details={"asset": asset_path}
            )
    available = set(files)
    for path, content in files.items():
        if path.endswith(".css"):
            _validate_css(path, content, available)
    return manifest, files


def _safe_rel_asset(value: str) -> bool:
    path = PurePosixPath(str(value).replace("\\", "/"))
    return bool(value) and not path.is_absolute() and ".." not in path.parts


def _live_manifest(theme: Any) -> dict:
    """Prefere o theme.json instalado em media/themes para o mapa de assets ao vivo."""

    stored = dict(theme.manifest or {})
    disk = _themes_root() / theme.storage_path / "theme.json"
    if not disk.is_file():
        return stored
    try:
        data = json.loads(disk.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return stored
    if not isinstance(data, dict):
        return stored
    disk_assets = data.get("assets")
    if isinstance(disk_assets, dict):
        merged = dict(stored.get("assets") or {})
        for key, value in disk_assets.items():
            if isinstance(key, str) and isinstance(value, str) and _safe_rel_asset(value):
                merged[key] = value
        stored["assets"] = merged
    pointer = data.get("metadata")
    if isinstance(pointer, str) and _safe_rel_asset(pointer) and pointer == METADATA_FILENAME:
        stored["metadata"] = pointer
    locales = data.get("locales")
    if isinstance(locales, str) and locales == LOCALES_DIR:
        stored["locales"] = LOCALES_DIR
    return stored


def _live_metadata(theme: Any, manifest: dict) -> dict | None:
    """Relê metadados.json do pacote instalado quando o manifesto o aponta."""

    pointer = manifest.get("metadata")
    if pointer != METADATA_FILENAME:
        return None
    disk = _themes_root() / theme.storage_path / METADATA_FILENAME
    if not disk.is_file():
        return empty_theme_metadata()
    try:
        return parse_theme_metadata(disk.read_bytes(), manifest.get("assets") or {})
    except (OSError, ValidationDomainError):
        return empty_theme_metadata()


def _published_locales(theme: Any, manifest: dict, base_url: str) -> dict[str, str] | None:
    """URLs públicas dos catálogos i18n instalados no pacote ativo."""

    if manifest.get("locales") != LOCALES_DIR:
        return None
    urls: dict[str, str] = {}
    root = _themes_root() / theme.storage_path
    for lang in LOCALE_LANGS:
        rel = f"{LOCALES_DIR}/{lang}.json"
        if (root / rel).is_file():
            urls[lang] = f"{base_url}{rel}"
    return urls or None


def _published_presentation(theme: Any, manifest: dict) -> dict | None:
    """Aplica o template escolhido na staff sem regravar o manifesto do ZIP."""

    presentation = manifest.get("presentation")
    chosen = str(getattr(theme, "selected_template", "") or "").strip()
    canonical = resolve_renderer(chosen) if chosen and is_supported_renderer(chosen) else None
    if isinstance(presentation, dict):
        if canonical:
            return {**presentation, "renderer": canonical}
        return presentation
    if canonical:
        return fallback_presentation(
            name=str(getattr(theme, "name", "") or ""),
            description=str(getattr(theme, "description", "") or ""),
            renderer=canonical,
        )
    return None


DEFAULT_THEME_NAME = "PDL Classic"
DEFAULT_THEME_DESCRIPTION = (
    "Visual clássico do PDL PRO — Aden, tipografia e a identidade original."
)


def _resolved_template(value: str | None) -> str | None:
    chosen = str(value or "").strip()
    if chosen and is_supported_renderer(chosen):
        return resolve_renderer(chosen)
    return None


def serialize_theme(theme: Any | None = None, *, default_template: str = "") -> dict:
    """Produz o contrato público; sem registro ativo retorna o default imutável."""

    if theme is None:
        chosen = _resolved_template(default_template)
        presentation = (
            fallback_presentation(
                name=DEFAULT_THEME_NAME,
                description=DEFAULT_THEME_DESCRIPTION,
                renderer=chosen,
            )
            if chosen
            else None
        )
        return {
            "id": "default", "package_id": None, "name": DEFAULT_THEME_NAME, "version": "2.0.0",
            "author": "PDL", "description": DEFAULT_THEME_DESCRIPTION,
            "active": True, "builtin": True, "base_url": "/theme/default/",
            "stylesheet_url": None, "assets": {}, "presentation": presentation, "layout": None,
            "pages": None,
            "metadata": None, "locales": None, "selected_template": chosen,
        }
    manifest = _live_manifest(theme)
    base_url = f"{settings.MEDIA_URL.rstrip('/')}/themes/{theme.storage_path}/"
    assets = {
        key: f"{base_url}{value}" for key, value in manifest.get("assets", {}).items()
    }
    chosen = str(getattr(theme, "selected_template", "") or "").strip() or None
    return {
        "id": theme.slug, "package_id": str(theme.id), "name": theme.name,
        "version": theme.version, "author": theme.author, "description": theme.description,
        "active": theme.is_active, "builtin": False, "base_url": base_url,
        "stylesheet_url": f"{base_url}{theme.entrypoint}", "assets": assets,
        "presentation": _published_presentation(theme, manifest),
        "layout": manifest.get("layout"),
        "pages": manifest.get("pages"),
        "metadata": _live_metadata(theme, manifest),
        "locales": _published_locales(theme, manifest, base_url),
        "selected_template": resolve_renderer(chosen) if chosen and is_supported_renderer(chosen) else chosen,
    }


def get_active_theme(packages: IThemePackageRepository) -> dict:
    return serialize_theme(packages.get_active(), default_template=packages.get_default_template())


def list_themes(packages: IThemePackageRepository) -> list[dict]:
    active_package = packages.exists_active()
    default = serialize_theme(default_template=packages.get_default_template())
    default["active"] = not active_package
    return [default, *(serialize_theme(theme) for theme in packages.list_all())]


def install_theme(
    upload: BinaryIO,
    *,
    size: int,
    user,
    packages: IThemePackageRepository,
    unit_of_work: UnitOfWork,
) -> dict:
    """Valida e publica um ZIP sem extrair caminhos fornecidos diretamente pelo cliente."""

    work = unit_of_work
    if size <= 0 or size > MAX_ARCHIVE_BYTES:
        raise ValidationDomainError("O ZIP deve ter no máximo 32 MB.")
    archive = upload.read(MAX_ARCHIVE_BYTES + 1)
    if len(archive) > MAX_ARCHIVE_BYTES:
        raise ValidationDomainError("O ZIP deve ter no máximo 32 MB.")
    manifest, files = _validate_package(archive)
    digest = hashlib.sha256(archive).hexdigest()
    slug, version = manifest["id"], manifest["version"]
    if packages.exists_slug_version(slug, version):
        raise ConflictError("Esta versão do tema já está instalada.")

    relative = f"{slug}/{version}-{digest[:12]}"
    root = _themes_root()
    final = (root / relative).resolve()
    if root not in final.parents or final.exists():
        raise ConflictError("O destino desta versão do tema já existe.")
    staging = Path(tempfile.mkdtemp(prefix=".install-", dir=root))
    try:
        for name, content in files.items():
            destination = (staging / name).resolve()
            if staging not in destination.parents:
                raise ValidationDomainError("O ZIP contém um caminho inseguro.")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        final.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging, final)
        _publish_nginx_readable(final)
        try:
            with work:
                theme = packages.create(
                    slug=slug,
                    name=manifest["name"].strip(),
                    version=version,
                    author=manifest.get("author", "").strip(),
                    description=manifest.get("description", "").strip(),
                    manifest=manifest,
                    content_hash=digest,
                    storage_path=relative,
                    entrypoint=manifest["entrypoint"],
                    installed_by=user,
                )
        except ConflictError:
            shutil.rmtree(final, ignore_errors=True)
            raise ConflictError("Esta versão do tema já está instalada.") from None
        return serialize_theme(theme)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if final.exists():
            shutil.rmtree(final, ignore_errors=True)
        raise


def activate_theme(
    package_id: str | None,
    packages: IThemePackageRepository,
    unit_of_work: UnitOfWork,
) -> dict:
    """Ativa uma versão sob UnitOfWork; ``None`` restaura o tema default."""

    work = unit_of_work
    with work:
        packages.deactivate_all()
        if package_id is None:
            payload = serialize_theme(default_template=packages.get_default_template())
            payload["active"] = True
            return payload
        theme = packages.lock_get(package_id)
        if theme is None:
            raise EntityNotFoundError("Tema não encontrado.")
        theme.is_active = True
        packages.save(theme, update_fields=("is_active", "updated_at"))
        return serialize_theme(theme)


def set_theme_template(
    package_id: str | None,
    template: str,
    packages: IThemePackageRepository,
    unit_of_work: UnitOfWork,
) -> dict:
    """Troca o layout do catálogo no default ou num pacote, sem reinstalar o ZIP."""

    chosen = ""
    if template:
        if not is_supported_renderer(template):
            raise ValidationDomainError("O template solicitado não faz parte do catálogo.")
        chosen = resolve_renderer(template)
    work = unit_of_work
    with work:
        if not package_id:
            packages.set_default_template(chosen)
            payload = serialize_theme(default_template=chosen)
            payload["active"] = not packages.exists_active()
            return payload
        theme = packages.lock_get(package_id)
        if theme is None:
            raise EntityNotFoundError("Tema não encontrado.")
        theme.selected_template = chosen
        packages.save(theme, update_fields=("selected_template", "updated_at"))
        return serialize_theme(theme)


def delete_theme(
    package_id: str,
    packages: IThemePackageRepository,
    unit_of_work: UnitOfWork,
) -> None:
    """Remove somente pacotes inativos e valida o destino antes da exclusão recursiva."""

    work = unit_of_work
    theme = packages.get(package_id)
    if theme is None:
        raise EntityNotFoundError("Tema não encontrado.")
    if theme.is_active:
        raise ConflictError("Ative outro tema antes de remover este pacote.")
    root = _themes_root()
    target = (root / theme.storage_path).resolve()
    if root not in target.parents:
        raise ValidationDomainError("O caminho armazenado para o tema é inválido.")
    trash = (root / f".delete-{theme.id}").resolve()
    if target.exists():
        os.replace(target, trash)
    try:
        with work:
            packages.delete(theme)
    except Exception:
        if trash.exists():
            os.replace(trash, target)
        raise
    if trash.exists():
        shutil.rmtree(trash)
