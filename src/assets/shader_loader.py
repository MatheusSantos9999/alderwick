"""Carregador de shaders GLSL 3.30 Core com injecao segura de constantes #define."""

from __future__ import annotations

import pathlib
from typing import Mapping

import moderngl

DEFAULT_SHADER_DIR: pathlib.Path = (
    pathlib.Path(__file__).resolve().parents[2] / "assets" / "shaders"
)


class ShaderLoader:
    """Le arquivos .glsl do disco e compila programas ModernGL com constantes fixas."""

    def __init__(self, shader_dir: pathlib.Path = DEFAULT_SHADER_DIR) -> None:
        """Define o diretorio raiz dos arquivos .glsl do projeto.

        Args:
            shader_dir: Diretorio contendo os arquivos .glsl.
        """
        self._shader_dir = shader_dir

    def read_source(
        self,
        filename: str,
        defines: Mapping[str, int | float] | None = None,
    ) -> str:
        """Carrega texto GLSL injetando #define logo apos a diretiva #version.

        Args:
            filename: Nome do arquivo dentro de assets/shaders/.
            defines: Mapa opcional nome -> constante numerica.

        Returns:
            Codigo-fonte GLSL pronto para compilacao.
        """
        raw = (self._shader_dir / filename).read_text(encoding="utf-8")
        if not defines:
            return raw
        return self._inject_defines(raw, defines)

    def compile_program(
        self,
        ctx: moderngl.Context,
        vert_file: str,
        frag_file: str,
        defines: Mapping[str, int | float] | None = None,
    ) -> moderngl.Program:
        """Compila par vertex/fragment shader a partir de arquivos .glsl.

        Args:
            ctx: Contexto ModernGL 3.30 Core.
            vert_file: Nome do vertex shader.
            frag_file: Nome do fragment shader.
            defines: Constantes opcionais injetadas no fragment shader.

        Returns:
            Programa OpenGL compilado.
        """
        vert_src = self.read_source(vert_file)
        frag_src = self.read_source(frag_file, defines=defines)
        return ctx.program(vertex_shader=vert_src, fragment_shader=frag_src)

    def _inject_defines(self, source: str, defines: Mapping[str, int | float]) -> str:
        """Insere diretivas #define imediatamente abaixo da linha #version.

        Args:
            source: Codigo GLSL original.
            defines: Pares nome -> valor constante.

        Returns:
            Codigo GLSL com constantes injetadas.
        """
        lines = source.splitlines()
        block = [f"#define {name} {value}" for name, value in defines.items()]
        if lines and lines[0].lstrip().startswith("#version"):
            return "\n".join([lines[0], *block, *lines[1:]]) + "\n"
        return "\n".join([*block, *lines]) + "\n"
