"""PRNG deterministico 64-bit (SplitMix64) + intervalo sem vies de Lemire em Python puro.

Referencias:
- SplitMix64: Steele, Lea & Flood (OOPSLA 2014); implementacao de Sebastiano Vigna
  (http://prng.di.unimi.it/splitmix64.c).
- Intervalo sem vies sem float: Daniel Lemire, "Fast Random Integer Generation in an Interval",
  ACM TOMACS 2019 (https://arxiv.org/abs/1805.10941).
"""

from __future__ import annotations

from typing import Sequence, TypeVar

T = TypeVar("T")

MASK64: int = (1 << 64) - 1
SPLITMIX_INCREMENT: int = 0x9E3779B97F4A7C15
SPLITMIX_MUL_1: int = 0xBF58476D1CE4E5B9
SPLITMIX_MUL_2: int = 0x94D049BB133111EB
TWO_POW_64: int = 1 << 64


def mix64(value: int) -> int:
    """Aplica o finalizador MurmurHash3/SplitMix64 em um inteiro mascarado a 64 bits.

    Args:
        value: Inteiro qualquer de entrada.

    Returns:
        Inteiro sem sinal de 64 bits com alta avalancha de bits.
    """
    z = value & MASK64
    z = ((z ^ (z >> 30)) * SPLITMIX_MUL_1) & MASK64
    z = ((z ^ (z >> 27)) * SPLITMIX_MUL_2) & MASK64
    return (z ^ (z >> 31)) & MASK64


class DeterministicRNG:
    """Gerador pseudoaleatorio 100% deterministico em inteiros de 64 bits (zero float)."""

    def __init__(self, seed: int) -> None:
        """Inicializa o estado interno de 64 bits e preserva a semente raiz para forks.

        Args:
            seed: Semente inteira inicial.
        """
        self._root_seed: int = seed & MASK64
        self._state: int = self._root_seed

    @property
    def root_seed(self) -> int:
        """Retorna a semente raiz de 64 bits usada na criacao deste fluxo.

        Returns:
            Inteiro sem sinal de 64 bits.
        """
        return self._root_seed

    def next_u64(self) -> int:
        """Avanca o estado SplitMix64 e produz o proximo inteiro uniforme de 64 bits.

        Returns:
            Inteiro uniforme em [0, 2^64 - 1].
        """
        self._state = (self._state + SPLITMIX_INCREMENT) & MASK64
        return mix64(self._state)

    def rand_below(self, bound: int) -> int:
        """Sorteia inteiro uniforme em [0, bound) via multiplicacao de Lemire sem vies.

        Args:
            bound: Limite superior exclusivo estritamente positivo.

        Returns:
            Inteiro uniforme no intervalo [0, bound).
        """
        if bound <= 0:
            raise ValueError(f"bound deve ser > 0, recebido {bound}")
        product = self.next_u64() * bound
        low = product & MASK64
        if low < bound:
            threshold = TWO_POW_64 % bound
            while low < threshold:
                product = self.next_u64() * bound
                low = product & MASK64
        return product >> 64

    def randint(self, low: int, high: int) -> int:
        """Sorteia inteiro uniforme no intervalo fechado [low, high].

        Args:
            low: Limite inferior inclusivo.
            high: Limite superior inclusivo (>= low).

        Returns:
            Inteiro sorteado em [low, high].
        """
        if high < low:
            raise ValueError(f"Intervalo invalido: low={low} > high={high}")
        return low + self.rand_below(high - low + 1)

    def chance(self, numerator: int, denominator: int) -> bool:
        """Avalia probabilidade racional inteira numerator/denominator sem usar float.

        Args:
            numerator: Numerador inteiro (0..denominator).
            denominator: Denominador positivo.

        Returns:
            True com probabilidade exata numerator/denominator.
        """
        if denominator <= 0:
            raise ValueError(f"denominator deve ser > 0, recebido {denominator}")
        return self.rand_below(denominator) < numerator

    def choice(self, items: Sequence[T]) -> T:
        """Seleciona um elemento de sequencia ordenada sem depender de hash.

        Args:
            items: Sequencia nao vazia.

        Returns:
            Elemento escolhido deterministicamente.
        """
        if not items:
            raise ValueError("Sequencia vazia em choice()")
        return items[self.rand_below(len(items))]

    def weighted_choice(self, weighted_items: Sequence[tuple[T, int]]) -> T:
        """Seleciona item proporcional a pesos inteiros positivos (zero float).

        Args:
            weighted_items: Sequencia de pares (item, peso_inteiro > 0).

        Returns:
            Item selecionado conforme o peso.
        """
        total = sum(weight for _, weight in weighted_items)
        if total <= 0:
            raise ValueError("Soma de pesos deve ser positiva")
        pick = self.rand_below(total)
        acc = 0
        for item, weight in weighted_items:
            acc += weight
            if pick < acc:
                return item
        return weighted_items[-1][0]

    def shuffled(self, items: Sequence[T]) -> list[T]:
        """Retorna copia embaralhada via Fisher-Yates deterministico com Lemire.

        Args:
            items: Sequencia de entrada (nao e modificada).

        Returns:
            Nova lista com os mesmos elementos embaralhados.
        """
        out = list(items)
        for i in range(len(out) - 1, 0, -1):
            j = self.rand_below(i + 1)
            out[i], out[j] = out[j], out[i]
        return out

    def fork(self, namespace: int, index: int) -> DeterministicRNG:
        """Deriva sub-fluxo isolado a partir da semente raiz, namespace e indice inteiros.

        Args:
            namespace: Constante inteira identificando o dominio (distrito, NPC, prop).
            index: Indice inteiro do sub-elemento dentro do namespace.

        Returns:
            Novo DeterministicRNG independente de sorteios em outros sub-fluxos.
        """
        ns_mix = mix64((namespace & MASK64) ^ SPLITMIX_INCREMENT)
        idx_mix = mix64(((index & MASK64) + 1) * SPLITMIX_MUL_1)
        child_seed = mix64(self._root_seed ^ ns_mix ^ ((idx_mix << 1) & MASK64))
        return DeterministicRNG(child_seed)
