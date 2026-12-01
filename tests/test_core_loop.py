"""Testes unitarios do game loop (clamp de dt modal), EventBus e configuracoes."""

from __future__ import annotations

from tests.unit_support import approx, make_load_tests


from config.display import QualityPreset
from config.performance import FIXED_TIMESTEP_S, MAX_FRAME_DT_S, QUALITY_PROFILES
from src.core.events import EventBus
from src.core.loop import FrameMetrics, GameLoop


class ScriptedCallbacks:
    """Callbacks deterministicos para validar passos fixos do GameLoop."""

    def __init__(self, steps_before_stop: int = 10) -> None:
        """Define quantos quadros executar antes de encerrar o loop.

        Args:
            steps_before_stop: Quantidade de retornos True de poll_events.
        """
        self._remaining = steps_before_stop
        self.fixed_calls: list[float] = []
        self.render_alphas: list[float] = []

    def poll_events(self) -> bool:
        """Retorna True ate esgotar o contador programado.

        Returns:
            True enquanto houver quadros pendentes.
        """
        if self._remaining <= 0:
            return False
        self._remaining -= 1
        return True

    def fixed_update(self, dt: float) -> None:
        """Registra cada passo fixo de simulacao recebido.

        Args:
            dt: Passo fixo recebido do loop.
        """
        self.fixed_calls.append(dt)

    def render(self, alpha: float) -> None:
        """Registra o fator de interpolacao enviado a renderizacao.

        Args:
            alpha: Fracao do acumulador.
        """
        self.render_alphas.append(alpha)


def test_game_loop_clamps_windows_modal_drag_spike() -> None:
    """Confirma que pico de 6 s ao arrastar janela e limitado em dt e ignorado no FPS."""
    times = iter([0.0, 0.016, 6.016, 6.032])
    callbacks = ScriptedCallbacks(steps_before_stop=3)
    loop = GameLoop(
        callbacks=callbacks,
        clock_fn=lambda: next(times),
        sleep_fn=lambda _: None,
    )

    assert loop.step() is True
    assert loop.step() is True  # pico modal de 6.0 s
    assert loop.step() is True

    # 6.0 s foi limitado a MAX_FRAME_DT_S (0.1 s -> 6 passos fixos, nao 360)
    max_expected_steps = int((0.016 + MAX_FRAME_DT_S + 0.016) / FIXED_TIMESTEP_S) + 1
    assert len(callbacks.fixed_calls) <= max_expected_steps
    assert loop.metrics.discarded_spikes == 1
    assert loop.metrics.average_frame_ms() == approx(16.0, abs=0.1)


def test_frame_metrics_empty_and_p95() -> None:
    """Valida FrameMetrics vazio e calculo de p95 em amostras normais."""
    metrics = FrameMetrics(window_size=10)
    assert metrics.fps() == 0.0
    assert metrics.p95_frame_ms() == 0.0

    for ms in (10.0, 12.0, 14.0, 16.0, 20.0):
        metrics.record(ms / 1000.0)
    assert metrics.average_frame_ms() == approx(14.4)
    assert metrics.p95_frame_ms() == approx(20.0)


def test_event_bus_subscribe_publish_and_unsubscribe() -> None:
    """Garante entrega tipada de eventos e cancelamento limpo de inscricao."""
    bus = EventBus()
    received: list[str] = []
    handler = received.append

    bus.subscribe(str, handler)
    bus.publish("alderwick")
    bus.publish(123)
    bus.unsubscribe(str, handler)
    bus.publish("ignorado")

    assert received == ["alderwick"]


def test_quality_profiles_respect_igpu_sim_constraints() -> None:
    """Confirma que --igpu-sim usa luz a 50% e no maximo 4 luzes."""
    sim = QUALITY_PROFILES[QualityPreset.IGPU_SIM]
    assert sim.light_scale_pct == 50
    assert sim.max_lights == 4
    assert QUALITY_PROFILES[QualityPreset.HIGH].max_lights == 8


load_tests = make_load_tests(globals())
