"""Persistencia e validacao defensiva de configuracoes de video (settings.json)."""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping, Sequence, TypeVar

from config.display import (
    DEFAULT_WINDOW_SIZE,
    FPS_LIMIT_OPTIONS,
    LIGHT_SCALE_OPTIONS,
    MAX_WINDOW_HEIGHT,
    MAX_WINDOW_WIDTH,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    DisplayMode,
    QualityPreset,
    ScaleMode,
)
from config.performance import QUALITY_PROFILES, TARGET_FPS

EnumT = TypeVar("EnumT", bound=StrEnum)


@dataclass(frozen=True)
class DisplaySettings:
    """Representa todas as preferencias de video persistiveis pelo jogador."""

    mode: DisplayMode = DisplayMode.WINDOWED
    width: int = DEFAULT_WINDOW_SIZE[0]
    height: int = DEFAULT_WINDOW_SIZE[1]
    scale_mode: ScaleMode = ScaleMode.INTEGER
    vsync: bool = True
    fps_limit: int = TARGET_FPS
    quality: QualityPreset = QualityPreset.HIGH
    light_scale_pct: int = 100

    def to_dict(self) -> dict[str, object]:
        """Serializa as configuracoes para dicionario compativel com JSON.

        Returns:
            Dicionario pronto para json.dumps.
        """
        return {
            "mode": self.mode.value,
            "width": self.width,
            "height": self.height,
            "scale_mode": self.scale_mode.value,
            "vsync": self.vsync,
            "fps_limit": self.fps_limit,
            "quality": self.quality.value,
            "light_scale_pct": self.light_scale_pct,
        }


class SettingsStore:
    """Carrega, valida e grava settings.json com fallback seguro para defeitos."""

    def __init__(
        self,
        path: pathlib.Path,
        supported_resolutions: Sequence[tuple[int, int]] | None = None,
    ) -> None:
        """Configura o caminho do JSON e as resolucoes validas do monitor.

        Args:
            path: Caminho completo do arquivo settings.json.
            supported_resolutions: Resolucoes permitidas; None aceita faixa segura.
        """
        self._path = path
        self._supported = (
            tuple(supported_resolutions) if supported_resolutions is not None else None
        )

    def defaults(self) -> DisplaySettings:
        """Retorna configuracao padrao segura garantidamente suportada.

        Returns:
            Instancia DisplaySettings com valores padrao.
        """
        width, height = self._safe_default_resolution()
        profile = QUALITY_PROFILES[QualityPreset.HIGH]
        return DisplaySettings(
            width=width,
            height=height,
            light_scale_pct=profile.light_scale_pct,
        )

    def load(self) -> DisplaySettings:
        """Le settings.json do disco, retornando padroes seguros se falhar.

        Returns:
            DisplaySettings validado e pronto para uso.
        """
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return self.defaults()
        if not isinstance(raw, dict):
            return self.defaults()
        return self.validate(raw)

    def save(self, settings: DisplaySettings) -> None:
        """Grava as configuracoes validadas em JSON legivel UTF-8.

        Args:
            settings: Configuracao a persistir.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(settings.to_dict(), indent=2, ensure_ascii=False)
        self._path.write_text(payload + "\n", encoding="utf-8")

    def reset_defaults(self) -> DisplaySettings:
        """Restaura configuracoes padrao, grava em disco e as retorna.

        Returns:
            DisplaySettings padrao recem-persistido.
        """
        default_cfg = self.defaults()
        self.save(default_cfg)
        return default_cfg

    def validate(self, raw: Mapping[str, object]) -> DisplaySettings:
        """Valida dicionario bruto substituindo campos invalidos por padroes seguros.

        Args:
            raw: Dicionario carregado de JSON.

        Returns:
            DisplaySettings com todos os campos dentro de faixas validas.
        """
        base = self.defaults()
        w, h = self._parse_resolution(raw.get("width"), raw.get("height"))
        mode = self._parse_enum(raw.get("mode"), DisplayMode, base.mode)
        scale = self._parse_enum(raw.get("scale_mode"), ScaleMode, base.scale_mode)
        vsync = raw["vsync"] if isinstance(raw.get("vsync"), bool) else base.vsync
        fps = self._parse_option(raw.get("fps_limit"), FPS_LIMIT_OPTIONS, base.fps_limit)
        quality = self._parse_enum(raw.get("quality"), QualityPreset, base.quality)
        default_light = QUALITY_PROFILES[quality].light_scale_pct
        light_pct = self._parse_option(raw.get("light_scale_pct"), LIGHT_SCALE_OPTIONS, default_light)
        return DisplaySettings(mode, w, h, scale, vsync, fps, quality, light_pct)

    def _safe_default_resolution(self) -> tuple[int, int]:
        """Seleciona resolucao padrao dentro da lista suportada quando fornecida.

        Returns:
            Par (largura, altura) garantidamente valido.
        """
        if not self._supported or DEFAULT_WINDOW_SIZE in self._supported:
            return DEFAULT_WINDOW_SIZE
        return self._supported[0]

    def _parse_enum(
        self,
        value: object,
        enum_cls: type[EnumT],
        fallback: EnumT,
    ) -> EnumT:
        """Converte string para membro de StrEnum com fallback seguro.

        Args:
            value: Valor bruto vindo do JSON.
            enum_cls: Classe de enum esperada.
            fallback: Valor padrao em caso de erro.

        Returns:
            Membro valido de enum_cls.
        """
        if not isinstance(value, str):
            return fallback
        try:
            return enum_cls(value)
        except ValueError:
            return fallback

    def _parse_option(
        self,
        value: object,
        allowed: Sequence[int],
        fallback: int,
    ) -> int:
        """Valida inteiro (excluindo bool) contra uma lista de opcoes permitidas.

        Args:
            value: Valor bruto vindo do JSON.
            allowed: Sequencia de inteiros aceitos.
            fallback: Valor padrao em caso de invalidez.

        Returns:
            Inteiro pertencente a allowed ou fallback.
        """
        if isinstance(value, bool) or not isinstance(value, int):
            return fallback
        return value if value in allowed else fallback

    def _parse_resolution(self, raw_w: object, raw_h: object) -> tuple[int, int]:
        """Valida largura e altura contra limites seguros e modos do monitor.

        Args:
            raw_w: Largura bruta do JSON.
            raw_h: Altura bruta do JSON.

        Returns:
            Par (largura, altura) valido ou resolucao padrao segura.
        """
        fallback = self._safe_default_resolution()
        if not self._is_strict_int(raw_w) or not self._is_strict_int(raw_h):
            return fallback
        pair = (int(raw_w), int(raw_h))
        if not self._resolution_in_bounds(pair):
            return fallback
        if self._supported is not None and pair not in self._supported:
            return fallback
        return pair

    def _is_strict_int(self, value: object) -> bool:
        """Verifica se o valor e int estrito, descartando bool.

        Args:
            value: Valor a inspecionar.

        Returns:
            True apenas para inteiros que nao sejam booleanos.
        """
        return isinstance(value, int) and not isinstance(value, bool)

    def _resolution_in_bounds(self, pair: tuple[int, int]) -> bool:
        """Confere se o par (largura, altura) esta nos limites suportados.

        Args:
            pair: Par de dimensoes em pixels.

        Returns:
            True se estiver dentro da faixa segura de config.display.
        """
        w_ok = MIN_WINDOW_WIDTH <= pair[0] <= MAX_WINDOW_WIDTH
        h_ok = MIN_WINDOW_HEIGHT <= pair[1] <= MAX_WINDOW_HEIGHT
        return w_ok and h_ok
