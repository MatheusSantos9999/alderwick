"""Sessao de exploracao unificada entre cidade exterior, interiores e transicoes fade."""

from __future__ import annotations

from config.world import TILE_SIZE
from src.domain.lighting_model import CameraRect, LightCuller, LightRegistry, LightSource
from src.domain.time.ambient import AmbientState, ambient_at
from src.domain.time.clock import GameClock
from src.domain.world.collider import CityExplorer, compute_clamped_camera
from src.domain.world.emissive_lights import select_city_visible_lights
from src.domain.world.interior_explorer import InteriorExplorer
from src.domain.world.interior_gen import generate_interior
from src.domain.world.interior_schema import InteriorMap, room_spec_for_kind
from src.domain.world.schema import BuildingSpec, CityMap
from src.domain.world.transition import (
    SceneFadeTransition,
    TransitionTarget,
    compute_interior_ambient,
    compute_interior_camera,
    find_nearby_door,
    is_near_interior_exit,
)


class WorldSceneSession:
    """Gerencia navegacao exterior/interior, cache de interiores e transicoes suaves."""

    def __init__(self, city: CityMap, tile_size: int = TILE_SIZE) -> None:
        """Inicializa explorador exterior, indice de edificios e maquina de fade."""
        self._city, self._tile_size = city, tile_size
        self._city_explorer = CityExplorer(city, tile_size)
        self._buildings: dict[str, tuple[int, BuildingSpec]] = {
            b.building_id: (idx, b) for idx, b in enumerate(city.buildings)
        }
        self._interior_cache: dict[str, InteriorMap] = {}
        self._active_interior: InteriorMap | None = None
        self._interior_explorer: InteriorExplorer | None = None
        self._fade = SceneFadeTransition()

    @property
    def city_explorer(self) -> CityExplorer:
        """Expoe CityExplorer exterior para compatibilidade com testes existentes."""
        return self._city_explorer

    @property
    def active_interior(self) -> InteriorMap | None:
        """Retorna InteriorMap atualmente ativo ou None quando o jogador esta na cidade."""
        return self._active_interior

    @property
    def fade_alpha(self) -> float:
        """Retorna opacidade preta atual do fade de entrada/saida em [0.0, 1.0]."""
        return self._fade.alpha

    @property
    def player_x(self) -> float:
        """Retorna coordenada X do jogador no espaco da cena ativa (cidade ou interior)."""
        return self._interior_explorer.x if self._interior_explorer is not None else self._city_explorer.x

    @property
    def player_y(self) -> float:
        """Retorna coordenada Y do jogador no espaco da cena ativa (cidade ou interior)."""
        return self._interior_explorer.y if self._interior_explorer is not None else self._city_explorer.y

    @property
    def player_radius(self) -> float:
        """Retorna raio de colisao do jogador na cena ativa."""
        return self._interior_explorer.radius if self._interior_explorer is not None else self._city_explorer.radius

    def get_or_build_interior(self, building_id: str) -> InteriorMap:
        """Retorna interior cacheado ou gera deterministicamente a partir do BuildingSpec."""
        hit = self._interior_cache.get(building_id)
        if hit is not None:
            return hit
        idx, bldg = self._buildings[building_id]
        room = generate_interior(bldg, self._city.params.seed, idx)
        self._interior_cache[building_id] = room
        return room

    def interaction_prompt(self) -> str:
        """Retorna texto contextual de porta (entrar/sair) ou string vazia fora do raio."""
        if self._fade.active:
            return ""
        if self._active_interior is not None:
            near = is_near_interior_exit(self._active_interior, self.player_x, self.player_y, float(self._tile_size))
            return f"[E] Sair de {self._active_interior.title} para Alderwick" if near else ""
        bldg = find_nearby_door(self._city, self._city_explorer.x, self._city_explorer.y, float(self._tile_size))
        return f"[E] Entrar: {room_spec_for_kind(bldg.kind).title_pt}" if bldg is not None else ""

    def trigger_interact(self) -> bool:
        """Aciona entrada em porta proxima ou saida pelo tapete de interior com fade."""
        if self._fade.active:
            return False
        if self._active_interior is not None:
            if is_near_interior_exit(self._active_interior, self.player_x, self.player_y, float(self._tile_size)):
                return self._fade.start(TransitionTarget("EXIT", self._active_interior.building_id))
            return False
        bldg = find_nearby_door(self._city, self._city_explorer.x, self._city_explorer.y, float(self._tile_size))
        return self._fade.start(TransitionTarget("ENTER", bldg.building_id)) if bldg is not None else False

    def update_fade(self, raw_dt: float) -> None:
        """Avanca fade em tempo real e executa troca atomica de cena no ponto medio preto."""
        target = self._fade.update(raw_dt)
        if target is None:
            return
        if target.mode == "ENTER":
            self._enter_building(target.building_id)
        elif target.mode == "EXIT":
            self._exit_interior()

    def move(self, ix: float, iy: float, dt: float) -> None:
        """Desloca o explorador ativo bloqueando movimento durante fade e saindo no tapete."""
        if self._fade.active:
            return
        if self._interior_explorer is not None and self._active_interior is not None:
            self._interior_explorer.move(ix, iy, dt)
            if self._interior_explorer.tile_coords == self._active_interior.exit_tile:
                self._fade.start(TransitionTarget("EXIT", self._active_interior.building_id))
            return
        self._city_explorer.move(ix, iy, dt)

    def compute_camera(self, view_w: float, view_h: float) -> tuple[float, float]:
        """Calcula origem da camera centralizada na sala interna ou limitada na cidade."""
        t = float(self._tile_size)
        if self._active_interior is not None:
            rw, rh = self._active_interior.width * t, self._active_interior.height * t
            return compute_interior_camera(self.player_x, self.player_y, view_w, view_h, rw, rh)
        ww, wh = self._city.params.width * t, self._city.params.height * t
        return compute_clamped_camera(self.player_x, self.player_y, view_w, view_h, ww, wh)

    def select_lights(
        self,
        city_lights: LightRegistry,
        culler: LightCuller,
        cam: CameraRect,
        phase: str,
        max_lights: int,
        torch: LightSource,
    ) -> tuple[LightSource, ...]:
        """Retorna luzes internas (lareiras/forjas/velas/tocha) ou luzes culled da cidade."""
        if self._active_interior is not None:
            base = (torch, *self._active_interior.lights) if torch.enabled else self._active_interior.lights
            return base[:max_lights]
        return select_city_visible_lights(city_lights, culler, cam, phase, max_lights)

    def current_ambient(self, clock: GameClock) -> AmbientState:
        """Retorna perfil de luz ambiente interno aconchegante ou ciclo dia/noite externo."""
        if self._active_interior is not None:
            return compute_interior_ambient(self._active_interior, clock)
        return ambient_at(clock)

    def _enter_building(self, building_id: str) -> None:
        """Ativa o interior semantico e posiciona o jogador na entrada interna da sala."""
        room = self.get_or_build_interior(building_id)
        self._active_interior = room
        self._interior_explorer = InteriorExplorer(room, self._tile_size)

    def _exit_interior(self) -> None:
        """Retorna o jogador exatamente a soleira exterior (door_outside_tile) do edificio."""
        if self._active_interior is None:
            return
        rx, ry = self._active_interior.return_city_tile
        self._city_explorer.x = (rx + 0.5) * float(self._tile_size)
        self._city_explorer.y = (ry + 0.5) * float(self._tile_size)
        self._active_interior = None
        self._interior_explorer = None
