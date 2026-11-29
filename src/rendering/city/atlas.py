"""Carregador e cache NEAREST de folhas PNG Hi-Bit 2D e mascaras emissivas."""

from __future__ import annotations

import pathlib

import pygame

from config.assets import ASSET_SHEETS, SheetSpec

ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent.parent.parent


class CityAssetAtlas:
    """Carrega folhas 64x64 / 96x144 sob demanda com cache NEAREST por resolucao de destino."""

    def __init__(self, root_dir: pathlib.Path = ROOT_DIR) -> None:
        """Inicializa tabelas vazias e tenta carregar todas as folhas configuradas.

        Args:
            root_dir: Diretorio raiz do projeto contendo assets/.
        """
        self._root = root_dir
        self._specs: dict[str, SheetSpec] = {s.key: s for s in ASSET_SHEETS}
        self._sheets: dict[str, pygame.Surface] = {}
        self._emissives: dict[str, pygame.Surface] = {}
        self._scaled_cache: dict[tuple[str, int, int, int, int, bool], pygame.Surface] = {}
        self._load_all()

    @property
    def available(self) -> bool:
        """Retorna True se as folhas exteriores essenciais foram carregadas do disco."""
        required = ("ground_water", "walls_borders", "facades_tudor", "roofs_belfry", "doors")
        return all(key in self._sheets for key in required)

    def has_sheet(self, key: str) -> bool:
        """Verifica se uma folha especifica foi carregada com sucesso."""
        return key in self._sheets

    def clear_scaled_cache(self) -> None:
        """Limpa o cache de sprites reescalados (ex.: apos mudanca de zoom)."""
        self._scaled_cache.clear()

    def get_cell(
        self,
        sheet_key: str,
        row: int,
        col: int,
        width: int,
        height: int,
        emissive: bool = False,
    ) -> pygame.Surface | None:
        """Retorna celula (row, col) recortada e escalada por NEAREST no tamanho pedido.

        Args:
            sheet_key: Chave da folha em config.assets.ASSET_SHEETS.
            row: Linha da celula (base 0).
            col: Coluna da celula (base 0).
            width: Largura de destino em pixels.
            height: Altura de destino em pixels.
            emissive: Se True, consulta a mascara emissiva correspondente.

        Returns:
            pygame.Surface RGBA pronta para blit, ou None se ausente.
        """
        cache_key = (sheet_key, row, col, width, height, emissive)
        hit = self._scaled_cache.get(cache_key)
        if hit is not None:
            return hit
        surf = self._slice_and_scale(sheet_key, row, col, max(1, width), max(1, height), emissive)
        if surf is not None:
            self._scaled_cache[cache_key] = surf
        return surf

    def _load_all(self) -> None:
        """Carrega todas as folhas existentes em disco preservando canal alfa."""
        for spec in ASSET_SHEETS:
            base = self._try_load_png(self._root / spec.rel_path)
            if base is not None:
                self._sheets[spec.key] = base
            if spec.emissive_rel_path is not None:
                em = self._try_load_png(self._root / spec.emissive_rel_path)
                if em is not None:
                    self._emissives[spec.key] = em

    def _try_load_png(self, path: pathlib.Path) -> pygame.Surface | None:
        """Carrega um PNG RGBA de forma segura sem falhar em ambientes headless sem display."""
        if not path.exists():
            return None
        surf = pygame.image.load(str(path))
        if pygame.display.get_surface() is not None:
            return surf.convert_alpha()
        return surf

    def _slice_and_scale(
        self,
        sheet_key: str,
        row: int,
        col: int,
        width: int,
        height: int,
        emissive: bool,
    ) -> pygame.Surface | None:
        """Recorta a subsuperficie da celula e aplica escala NEAREST se necessario."""
        source = (self._emissives if emissive else self._sheets).get(sheet_key)
        spec = self._specs.get(sheet_key)
        if source is None or spec is None:
            return None
        rect = pygame.Rect(col * spec.cell_w, row * spec.cell_h, spec.cell_w, spec.cell_h)
        if not source.get_rect().contains(rect):
            return None
        sub = source.subsurface(rect)
        return sub.copy() if (width, height) == (spec.cell_w, spec.cell_h) else pygame.transform.scale(sub, (width, height))
