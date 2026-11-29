"""Esquema imutavel e builder mutavel de mapas de interiores semanticos."""

from __future__ import annotations

from dataclasses import dataclass

from config.interiors import (
    INTERIOR_SPECS_BY_KIND,
    InteriorFloor,
    InteriorProp,
    InteriorRoomSpec,
    InteriorWall,
)
from src.domain.lighting_model import LightSource


@dataclass(frozen=True)
class InteriorMap:
    """Representacao imutavel de um interior semantico ligado a um BuildingSpec."""

    interior_id: str
    building_id: str
    kind: str
    title: str
    width: int
    height: int
    base_floor: InteriorFloor
    floor: tuple[tuple[int, ...], ...]
    wall: tuple[tuple[int, ...], ...]
    props: tuple[tuple[int, ...], ...]
    collision: tuple[tuple[int, ...], ...]
    occluders: tuple[tuple[int, ...], ...]
    entry_spawn_tile: tuple[int, int]
    exit_tile: tuple[int, int]
    interact_tile: tuple[int, int]
    npc_anchors: tuple[tuple[int, int], ...]
    lights: tuple[LightSource, ...]
    return_city_tile: tuple[int, int]
    ambient_day_rgb: tuple[float, float, float]
    ambient_night_rgb: tuple[float, float, float]


class RoomGridBuilder:
    """Construtor mutavel de camadas de piso, parede e mobilia com espelhamento opcional."""

    def __init__(self, spec: InteriorRoomSpec, mirror_x: bool = False) -> None:
        """Inicializa grades vazias com moldura perimetral e tapete de saida central."""
        self.w, self.h, self.spec, self.mirror_x = spec.width, spec.height, spec, mirror_x
        self.floor = [[int(spec.base_floor) for _ in range(self.w)] for _ in range(self.h)]
        self.wall = [[int(InteriorWall.NONE) for _ in range(self.w)] for _ in range(self.h)]
        self.props = [[int(InteriorProp.EMPTY) for _ in range(self.w)] for _ in range(self.h)]
        self.npc_anchors: list[tuple[int, int]] = []
        self.interact_tile: tuple[int, int] = (self.w // 2, 3)
        self._init_shell()

    def _init_shell(self) -> None:
        """Carimba teto cutaway (linha 0), parede norte (linha 1) e bordas laterais/sul."""
        cx = self.w // 2
        for x in range(self.w):
            self.floor[0][x], self.wall[0][x] = int(InteriorFloor.VOID), int(InteriorWall.CAP_TOP)
            self.wall[1][x] = int(self.spec.wall_tile)
            self.wall[self.h - 1][x] = int(InteriorWall.BORDER_BOTTOM)
        for y in range(1, self.h - 1):
            self.wall[y][0] = int(InteriorWall.BORDER_LEFT)
            self.wall[y][self.w - 1] = int(InteriorWall.BORDER_RIGHT)
        self.wall[self.h - 1][cx] = int(InteriorWall.NONE)
        self.floor[self.h - 1][cx] = int(InteriorFloor.DOORMAT)

    def map_x(self, tx: int) -> int:
        """Aplica espelhamento horizontal deterministico quando habilitado."""
        return (self.w - 1 - tx) if self.mirror_x else tx

    def set_wall(self, tx: int, wall_id: InteriorWall, ty: int = 1) -> None:
        """Posiciona elemento arquitetonico na parede norte respeitando espelhamento."""
        self.wall[ty][self.map_x(tx)] = int(wall_id)

    def set_floor_rect(self, x0: int, y0: int, x1: int, y1: int, floor_id: InteriorFloor) -> None:
        """Pinta retangulo inclusivo de piso (tapete ou laje de lareira) no salao."""
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                self.floor[ty][self.map_x(tx)] = int(floor_id)

    def set_prop(self, tx: int, ty: int, prop_id: InteriorProp) -> None:
        """Posiciona mobilia ou adorno em (tx, ty) respeitando espelhamento."""
        self.props[ty][self.map_x(tx)] = int(prop_id)

    def add_anchor(self, tx: int, ty: int, is_primary: bool = False) -> None:
        """Registra ponto caminhavel reservado para NPCs ou interacao principal."""
        pt = (self.map_x(tx), ty)
        self.npc_anchors.append(pt)
        if is_primary:
            self.interact_tile = pt


def room_spec_for_kind(kind: str) -> InteriorRoomSpec:
    """Retorna especificacao arquitetonica travada para o BuildingKind informado."""
    return INTERIOR_SPECS_BY_KIND.get(kind, INTERIOR_SPECS_BY_KIND["HOUSE"])
