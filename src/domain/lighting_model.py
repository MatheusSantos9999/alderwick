"""Modelos puros de iluminacao 2D, ciclo dia/noite, registro de luzes e cache 1D."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, Sequence

from config.lighting import (
    DEFAULT_AMBIENT_INTENSITY,
    DEFAULT_AMBIENT_RGB,
    DEFAULT_EMISSIVE_GAIN,
    LIGHT_MOVE_EPSILON_PX,
)


class LightKind(StrEnum):
    """Tipos de fonte luminosa suportados (pontual ou oscilante)."""

    POINT = "point"
    LANTERN = "lantern"
    CANDLE = "candle"
    HEARTH = "hearth"


@dataclass(frozen=True)
class AmbientProfile:
    """Define luz ambiente global (cor, intensidade e ganho emissivo) para dia/noite."""

    rgb: tuple[float, float, float] = DEFAULT_AMBIENT_RGB
    emissive_gain: float = DEFAULT_EMISSIVE_GAIN
    intensity: float = DEFAULT_AMBIENT_INTENSITY

    @property
    def effective_rgb(self) -> tuple[float, float, float]:
        """Retorna cor ambiente final multiplicada pela intensidade do ciclo dia/noite.

        Returns:
            Tripla RGB escalada >= 0.0 pronta para o shader de composicao.
        """
        gain = max(0.0, self.intensity)
        return (self.rgb[0] * gain, self.rgb[1] * gain, self.rgb[2] * gain)


@dataclass(frozen=True)
class OccluderBox:
    """Pegada estrutural (base de parede 3/4) que bloqueia raios no shadow map 1D."""

    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class CameraRect:
    """Retangulo visivel da camera em coordenadas de mundo (origem topo-esquerda)."""

    x: float
    y: float
    width: float
    height: float

    @property
    def center(self) -> tuple[float, float]:
        """Retorna o centro geometrico da camera no mundo.

        Returns:
            Par (cx, cy) em pixels logicos.
        """
        return (self.x + self.width * 0.5, self.y + self.height * 0.5)


@dataclass
class LightSource:
    """Representa uma fonte de luz dinamica ou estatica com suporte a fases do dia."""

    light_id: str
    x: float
    y: float
    radius: float
    color: tuple[float, float, float]
    intensity: float = 1.0
    kind: LightKind = LightKind.POINT
    flicker_amp: float = 0.0
    flicker_speed: float = 0.0
    phase: float = 0.0
    casts_shadow: bool = True
    active_phases: tuple[str, ...] = ()
    enabled: bool = True

    def is_active_for_phase(self, time_phase: str | None) -> bool:
        """Verifica se a luz deve permanecer acesa na fase atual do ciclo dia/noite.

        Args:
            time_phase: Nome da fase atual (ex.: 'NOITE') ou None para ignorar filtro.

        Returns:
            True quando a luz esta habilitada e ativa para a fase informada.
        """
        if not self.enabled:
            return False
        if time_phase is None or not self.active_phases:
            return True
        return time_phase in self.active_phases

    def effective_intensity(self, elapsed_s: float) -> float:
        """Calcula intensidade com oscilacao sutil sem invalidar o shadow map 1D.

        Args:
            elapsed_s: Tempo acumulado da simulacao em segundos.

        Returns:
            Intensidade modulada >= 0.0.
        """
        if self.flicker_amp <= 0.0 or self.flicker_speed <= 0.0:
            return self.intensity
        wave = math.sin(elapsed_s * self.flicker_speed + self.phase)
        return max(0.0, self.intensity * (1.0 + self.flicker_amp * wave))

    def intersects_camera(self, camera: CameraRect) -> bool:
        """Verifica se o quadrado envolvente da luz cruza a area da camera.

        Args:
            camera: Retangulo visivel atual da camera.

        Returns:
            True se alguma porcao da luz pode aparecer na tela.
        """
        in_x = (self.x + self.radius >= camera.x) and (self.x - self.radius <= camera.x + camera.width)
        in_y = (self.y + self.radius >= camera.y) and (self.y - self.radius <= camera.y + camera.height)
        return in_x and in_y


class ShadowProvider(Protocol):
    """Contrato abstrato de sombras (implementacao nula agora ou GPU 1D real)."""

    def shadows_enabled(self) -> bool:
        """Informa se sombras por raycasting estao habilitadas neste backend."""
        ...

    def sync_occluders(self, occluders: Sequence[OccluderBox], version: int) -> None:
        """Sincroniza geometria de oclusores quando a versao do mapa mudar."""
        ...


class NullShadowProvider:
    """Implementacao nula de ShadowProvider para visualizador 2D sem raycasting."""

    def shadows_enabled(self) -> bool:
        """Retorna False pois nao executa raycasting de sombras.

        Returns:
            Sempre False.
        """
        return False

    def sync_occluders(self, occluders: Sequence[OccluderBox], version: int) -> None:
        """Descarta sincronizacao de oclusores mantendo contrato compativel.

        Args:
            occluders: Pegadas oclusoras do mapa.
            version: Versao atual da camada.
        """
        _ = (occluders, version)


class LightRegistry:
    """Cadastro central de fontes de luz filtrado por fase do dia e camera."""

    def __init__(self) -> None:
        """Inicializa repositorio vazio de fontes de luz."""
        self._lights: dict[str, LightSource] = {}

    def register(self, light: LightSource) -> None:
        """Registra ou atualiza uma fonte luminosa pelo seu light_id.

        Args:
            light: Instancia LightSource a cadastrar.
        """
        self._lights[light.light_id] = light

    def unregister(self, light_id: str) -> None:
        """Remove uma fonte luminosa cadastrada caso exista.

        Args:
            light_id: Identificador unico da fonte.
        """
        self._lights.pop(light_id, None)

    def clear(self) -> None:
        """Remove todas as fontes cadastradas no registro."""
        self._lights.clear()

    def active_lights(self, time_phase: str | None = None) -> tuple[LightSource, ...]:
        """Retorna apenas fontes ativas na fase atual preservando ordem de registro.

        Args:
            time_phase: Fase atual do relogio ou None para retornar todas habilitadas.

        Returns:
            Tupla ordenada de fontes ativas.
        """
        return tuple(lt for lt in self._lights.values() if lt.is_active_for_phase(time_phase))


@dataclass(frozen=True)
class ActiveLightSlot:
    """Associa uma luz visivel a uma linha do atlas 1D e indica se precisa recalcular."""

    slot_index: int
    light: LightSource
    needs_shadow_rebuild: bool


@dataclass(frozen=True)
class _SlotSnapshot:
    """Estado cacheado de uma linha do atlas 1D para detectar mudancas."""

    light_id: str
    x: float
    y: float
    radius: float
    occluder_version: int


class LightCuller:
    """Seleciona luzes visiveis ate max_lights preservando slots cacheados no atlas 1D."""

    def __init__(self) -> None:
        """Inicializa tabela de cache por indice de linha do atlas 1D."""
        self._cache: dict[int, _SlotSnapshot] = {}

    def invalidate_all(self) -> None:
        """Forca reconstrucao de todas as linhas do atlas na proxima selecao."""
        self._cache.clear()

    def select_active(
        self,
        lights: Sequence[LightSource],
        camera: CameraRect,
        max_lights: int,
        occluder_version: int,
        current_phase: str | None = None,
    ) -> tuple[ActiveLightSlot, ...]:
        """Descarta luzes fora da camera ou inativas na fase e calcula dirty flags 1D.

        Args:
            lights: Todas as fontes luminosas presentes no mapa.
            camera: Retangulo da camera atual.
            max_lights: Limite de luzes do preset ativo.
            occluder_version: Versao atual da camada de oclusores.
            current_phase: Fase opcional do ciclo dia/noite para filtrar luzes.

        Returns:
            Tupla de ActiveLightSlot pronta para os passes GPU 1D e aditivo.
        """
        chosen = self._rank_visible(lights, camera, max_lights, current_phase)
        assignments = self._assign_stable_slots(chosen, max_lights)
        slots = [ActiveLightSlot(idx, lt, self._is_slot_dirty(idx, lt, occluder_version)) for idx, lt in assignments]
        self._cache = {
            idx: _SlotSnapshot(lt.light_id, lt.x, lt.y, lt.radius, occluder_version)
            for idx, lt in assignments
        }
        return tuple(slots)

    def _rank_visible(
        self,
        lights: Sequence[LightSource],
        camera: CameraRect,
        max_lights: int,
        current_phase: str | None,
    ) -> list[LightSource]:
        """Filtra luzes ativas no frustum e ordena por proximidade do centro da camera.

        Args:
            lights: Fontes candidatas.
            camera: Retangulo da camera.
            max_lights: Teto de luzes selecionadas.
            current_phase: Fase opcional do ciclo dia/noite.

        Returns:
            Lista limitada de luzes visiveis ordenadas por distancia.
        """
        cx, cy = camera.center
        visible = [
            lt for lt in lights
            if lt.radius > 0.0 and lt.is_active_for_phase(current_phase) and lt.intersects_camera(camera)
        ]
        visible.sort(key=lambda lt: (lt.x - cx) ** 2 + (lt.y - cy) ** 2)
        return visible[: max(0, max_lights)]

    def _assign_stable_slots(
        self,
        chosen: Sequence[LightSource],
        max_lights: int,
    ) -> list[tuple[int, LightSource]]:
        """Mantem cada luz ja ativa na mesma linha do atlas para preservar o cache.

        Args:
            chosen: Luzes escolhidas para o quadro atual.
            max_lights: Total de linhas disponiveis no atlas.

        Returns:
            Lista de pares (slot_index, light).
        """
        existing = {snap.light_id: idx for idx, snap in self._cache.items() if idx < max_lights}
        reused = [(existing[lt.light_id], lt) for lt in chosen if lt.light_id in existing]
        used = {idx for idx, _ in reused}
        pending = [lt for lt in chosen if lt.light_id not in existing]
        return self._fill_free_slots(reused, pending, used, max_lights)

    def _fill_free_slots(
        self,
        assigned: list[tuple[int, LightSource]],
        pending: list[LightSource],
        used: set[int],
        max_lights: int,
    ) -> list[tuple[int, LightSource]]:
        """Aloca as linhas livres restantes do atlas para luzes recem-entradas.

        Args:
            assigned: Luzes que mantiveram seu slot anterior.
            pending: Luzes novas que precisam de slot livre.
            used: Conjunto de indices ja ocupados.
            max_lights: Limite superior de indices.

        Returns:
            Lista ordenada por slot_index.
        """
        free = [idx for idx in range(max_lights) if idx not in used]
        for slot, light in zip(free, pending):
            assigned.append((slot, light))
        assigned.sort(key=lambda item: item[0])
        return assigned

    def _is_slot_dirty(
        self,
        slot_index: int,
        light: LightSource,
        occluder_version: int,
    ) -> bool:
        """Verifica se a linha do atlas 1D precisa ser recalculada na GPU.

        Args:
            slot_index: Indice da linha do atlas.
            light: Luz associada a essa linha.
            occluder_version: Versao atual dos oclusores.

        Returns:
            True quando o shadow map 1D precisa rodar novamente.
        """
        if not light.casts_shadow:
            return False
        prev = self._cache.get(slot_index)
        if prev is None or prev.light_id != light.light_id:
            return True
        if prev.occluder_version != occluder_version or prev.radius != light.radius:
            return True
        moved_x = abs(prev.x - light.x) >= LIGHT_MOVE_EPSILON_PX
        moved_y = abs(prev.y - light.y) >= LIGHT_MOVE_EPSILON_PX
        return moved_x or moved_y
