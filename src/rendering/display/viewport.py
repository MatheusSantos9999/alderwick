"""Calculo de viewport pixel-perfect, barras pretas e conversao de mouse."""

from __future__ import annotations

from dataclasses import dataclass

from config.display import LOGICAL_HEIGHT, LOGICAL_WIDTH, ScaleMode


@dataclass(frozen=True)
class ViewportRect:
    """Descreve o retangulo de destino OpenGL e as dimensoes das barras pretas."""

    x: int
    y: int
    width: int
    height: int
    scale_x: float
    scale_y: float
    bar_left: int
    bar_right: int
    bar_top: int
    bar_bottom: int

    def as_gl_tuple(self) -> tuple[int, int, int, int]:
        """Retorna (x, y, largura, altura) pronto para ctx.viewport do OpenGL.

        Returns:
            Tupla de quatro inteiros na origem inferior-esquerda.
        """
        return (self.x, self.y, self.width, self.height)


class ViewportCalculator:
    """Calcula retangulo de escala (Inteira/Ajustar/Esticar) e mapeia o mouse."""

    def __init__(
        self,
        logical_width: int = LOGICAL_WIDTH,
        logical_height: int = LOGICAL_HEIGHT,
    ) -> None:
        """Define a resolucao logica fixa usada em todos os calculos de escala.

        Args:
            logical_width: Largura logica em pixels.
            logical_height: Altura logica em pixels.
        """
        self._logical_w = logical_width
        self._logical_h = logical_height

    def compute(self, win_w: int, win_h: int, scale_mode: ScaleMode) -> ViewportRect:
        """Calcula o viewport e as barras pretas para o tamanho de janela atual.

        Args:
            win_w: Largura atual da janela em pixels.
            win_h: Altura atual da janela em pixels.
            scale_mode: Modo de escala escolhido pelo jogador.

        Returns:
            ViewportRect contendo coordenadas, escalas e barras pretas.
        """
        safe_w = max(1, win_w)
        safe_h = max(1, win_h)
        if scale_mode is ScaleMode.STRETCH:
            return self._build_rect(safe_w, safe_h, safe_w, safe_h)
        if scale_mode is ScaleMode.INTEGER:
            return self._compute_integer(safe_w, safe_h)
        return self._compute_fit(safe_w, safe_h)

    def to_logical_coords(
        self,
        mouse_x: float,
        mouse_y: float,
        viewport: ViewportRect,
    ) -> tuple[float, float] | None:
        """Converte cursor na janela (topo-esquerda) para coordenadas logicas.

        Args:
            mouse_x: Posicao horizontal do mouse na janela.
            mouse_y: Posicao vertical do mouse na janela.
            viewport: Retangulo de exibicao ativo.

        Returns:
            Par (x_logico, y_logico) ou None se o mouse estiver sobre barras pretas.
        """
        rel_x = mouse_x - float(viewport.bar_left)
        rel_y = mouse_y - float(viewport.bar_top)
        inside_x = 0.0 <= rel_x < float(viewport.width)
        inside_y = 0.0 <= rel_y < float(viewport.height)
        if not (inside_x and inside_y):
            return None
        return (rel_x / viewport.scale_x, rel_y / viewport.scale_y)

    def _compute_integer(self, win_w: int, win_h: int) -> ViewportRect:
        """Calcula maior escala inteira possivel ou cai para Ajustar se menor que 1x.

        Args:
            win_w: Largura segura da janela.
            win_h: Altura segura da janela.

        Returns:
            ViewportRect centralizado com fator inteiro exato.
        """
        factor = min(win_w // self._logical_w, win_h // self._logical_h)
        if factor < 1:
            return self._compute_fit(win_w, win_h)
        return self._build_rect(win_w, win_h, self._logical_w * factor, self._logical_h * factor)

    def _compute_fit(self, win_w: int, win_h: int) -> ViewportRect:
        """Calcula maior retangulo proporcional preservando aspecto 16:9.

        Args:
            win_w: Largura segura da janela.
            win_h: Altura segura da janela.

        Returns:
            ViewportRect centralizado com escala fracionaria uniforme.
        """
        factor = min(win_w / self._logical_w, win_h / self._logical_h)
        target_w = max(1, int(round(self._logical_w * factor)))
        target_h = max(1, int(round(self._logical_h * factor)))
        return self._build_rect(win_w, win_h, target_w, target_h)

    def _build_rect(self, win_w: int, win_h: int, view_w: int, view_h: int) -> ViewportRect:
        """Monta ViewportRect centralizado e calcula espessura das quatro barras.

        Args:
            win_w: Largura da janela.
            win_h: Altura da janela.
            view_w: Largura util da imagem escalada.
            view_h: Altura util da imagem escalada.

        Returns:
            Instancia imutavel de ViewportRect.
        """
        bar_left = (win_w - view_w) // 2
        bar_bottom = (win_h - view_h) // 2
        bar_right = win_w - view_w - bar_left
        bar_top = win_h - view_h - bar_bottom
        scale_x = view_w / float(self._logical_w)
        scale_y = view_h / float(self._logical_h)
        return ViewportRect(
            bar_left, bar_bottom, view_w, view_h, scale_x, scale_y,
            bar_left, bar_right, bar_top, bar_bottom,
        )
