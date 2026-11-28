"""Auditor AST de qualidade: corpo <= 10 linhas, docstrings, tipos e ciclos."""

from __future__ import annotations

import ast
import pathlib
import sys
from dataclasses import dataclass

MAX_BODY_LINES: int = 10
AUDIT_ROOTS: tuple[str, ...] = ("config", "src", "tools")
FORBIDDEN_DOMAIN_IMPORTS: tuple[str, ...] = ("pygame", "moderngl")
EXEMPT_PARAM_NAMES: tuple[str, ...] = ("self", "cls")
ROOT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AuditViolation:
    """Representa uma violacao detectada pela auditoria estatica AST."""

    category: str
    location: str
    detail: str


class FileAstAuditor:
    """Inspeciona um modulo Python quanto a tamanho de corpo, docstrings e tipos."""

    def __init__(self, path: pathlib.Path, root_dir: pathlib.Path) -> None:
        """Carrega codigo-fonte e constroi arvore AST do arquivo informado.

        Args:
            path: Caminho absoluto do arquivo Python.
            root_dir: Diretorio raiz do projeto para formatar caminhos relativos.
        """
        self._path = path
        self._rel = path.relative_to(root_dir).as_posix()
        self._lines = path.read_text(encoding="utf-8").splitlines()
        self._tree = ast.parse("\n".join(self._lines), filename=str(path))

    @property
    def tree(self) -> ast.Module:
        """Retorna a arvore AST ja analisada do modulo.

        Returns:
            No raiz ast.Module.
        """
        return self._tree

    def audit(self) -> tuple[list[AuditViolation], int]:
        """Executa todas as verificacoes locais no arquivo atual.

        Returns:
            Tupla (lista_de_violacoes, total_de_funcoes_auditadas).
        """
        violations: list[AuditViolation] = []
        if not ast.get_docstring(self._tree):
            violations.append(AuditViolation("docstring", self._rel, "Modulo sem docstring"))
        fn_count = self._walk_nodes(self._tree, "", violations)
        self._check_domain_isolation(violations)
        return violations, fn_count

    def _walk_nodes(
        self,
        parent: ast.AST,
        prefix: str,
        violations: list[AuditViolation],
    ) -> int:
        """Percorre classes e funcoes acumulando violacoes de corpo, docstring e tipos.

        Args:
            parent: No AST pai a percorrer.
            prefix: Prefixo qualificado de classe/funcao.
            violations: Lista mutavel onde violacoes sao registradas.

        Returns:
            Quantidade de funcoes e metodos encontrados.
        """
        count = 0
        for node in ast.iter_child_nodes(parent):
            if isinstance(node, ast.ClassDef):
                count += self._audit_class(node, prefix, violations)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                count += 1 + self._audit_function(node, prefix, violations)
        return count

    def _audit_class(
        self,
        node: ast.ClassDef,
        prefix: str,
        violations: list[AuditViolation],
    ) -> int:
        """Valida docstring de uma classe e audita seus metodos internos.

        Args:
            node: No ast.ClassDef.
            prefix: Prefixo externo da classe.
            violations: Lista de violacoes.

        Returns:
            Quantidade de metodos auditados dentro da classe.
        """
        qual = f"{prefix}.{node.name}" if prefix else node.name
        if not ast.get_docstring(node):
            loc = f"{self._rel}:{node.lineno}"
            violations.append(AuditViolation("docstring", loc, f"Classe {qual} sem docstring"))
        return self._walk_nodes(node, qual, violations)

    def _audit_function(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        prefix: str,
        violations: list[AuditViolation],
    ) -> int:
        """Valida limite de 10 linhas de corpo, docstring e type hints da funcao.

        Args:
            node: No de definicao de funcao ou metodo.
            prefix: Prefixo qualificado.
            violations: Lista de violacoes.

        Returns:
            Quantidade de funcoes aninhadas auditadas.
        """
        qual = f"{prefix}.{node.name}" if prefix else node.name
        loc = f"{self._rel}:{node.lineno}"
        body_lines = self._count_body_lines(node)
        if body_lines > MAX_BODY_LINES:
            msg = f"{qual} tem {body_lines} linhas de corpo (max {MAX_BODY_LINES})"
            violations.append(AuditViolation("body_lines", loc, msg))
        if not ast.get_docstring(node):
            violations.append(AuditViolation("docstring", loc, f"{qual} sem docstring"))
        self._check_type_hints(node, qual, loc, violations)
        return self._walk_nodes(node, qual, violations)

    def _count_body_lines(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
        """Conta linhas fisicas nao vazias/nao comentarios do corpo sem docstring.

        Args:
            node: No da funcao.

        Returns:
            Quantidade de linhas efetivas de corpo.
        """
        stmts = self._statements_without_docstring(node.body)
        if not stmts:
            return 0
        start = stmts[0].lineno
        end = stmts[-1].end_lineno or stmts[-1].lineno
        active = [
            line for line in self._lines[start - 1 : end]
            if line.strip() and not line.strip().startswith("#")
        ]
        return len(active)

    def _statements_without_docstring(self, body: list[ast.stmt]) -> list[ast.stmt]:
        """Remove apenas o no inicial de docstring do corpo de uma funcao.

        Args:
            body: Lista de statements do corpo AST.

        Returns:
            Sublista contendo apenas os statements executaveis.
        """
        if not body:
            return []
        first = body[0]
        is_doc = (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        )
        return body[1:] if is_doc else body

    def _check_type_hints(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        qual: str,
        loc: str,
        violations: list[AuditViolation],
    ) -> None:
        """Verifica anotacoes de tipo nos parametros e no retorno da funcao.

        Args:
            node: No da funcao.
            qual: Nome qualificado.
            loc: Arquivo e linha.
            violations: Lista de violacoes.
        """
        missing = [a.arg for a in self._all_args(node.args) if self._needs_hint(a)]
        if missing:
            detail = f"{qual} sem type hint em: {', '.join(missing)}"
            violations.append(AuditViolation("type_hint", loc, detail))
        if node.returns is None:
            violations.append(AuditViolation("type_hint", loc, f"{qual} sem tipo de retorno"))

    def _all_args(self, args: ast.arguments) -> list[ast.arg]:
        """Coleta todos os parametros posicionais, nomeados e variadicos.

        Args:
            args: No ast.arguments.

        Returns:
            Lista consolidada de nos ast.arg.
        """
        items = list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)
        if args.vararg is not None:
            items.append(args.vararg)
        if args.kwarg is not None:
            items.append(args.kwarg)
        return items

    def _needs_hint(self, arg: ast.arg) -> bool:
        """Indica se um parametro obrigatoriamente precisa de anotacao de tipo.

        Args:
            arg: No do parametro.

        Returns:
            True se nao for self/cls e estiver sem anotacao.
        """
        return arg.arg not in EXEMPT_PARAM_NAMES and arg.annotation is None

    def _check_domain_isolation(self, violations: list[AuditViolation]) -> None:
        """Impede que modulos em src/domain/ importem pygame ou moderngl.

        Args:
            violations: Lista de violacoes.
        """
        if not self._rel.startswith("src/domain/"):
            return
        for mod, lineno in collect_imported_modules(self._tree):
            top = mod.split(".")[0]
            if top in FORBIDDEN_DOMAIN_IMPORTS:
                loc = f"{self._rel}:{lineno}"
                msg = f"Dominio nao pode importar {top}"
                violations.append(AuditViolation("layer_isolation", loc, msg))


def collect_imported_modules(tree: ast.Module) -> list[tuple[str, int]]:
    """Extrai pares (modulo_importado, linha) de todas as instrucoes import.

    Args:
        tree: Arvore AST do modulo.

    Returns:
        Lista de tuplas (nome_do_modulo, numero_da_linha).
    """
    imports: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append((node.module, node.lineno))
            imports.extend((f"{node.module}.{a.name}", node.lineno) for a in node.names if a.name != "*")
    return imports


def path_to_module(path: pathlib.Path, root_dir: pathlib.Path) -> str:
    """Converte caminho relativo .py para nome pontuado de modulo Python.

    Args:
        path: Caminho do arquivo Python.
        root_dir: Raiz do projeto.

    Returns:
        Nome pontuado do modulo (ex.: src.core.settings).
    """
    parts = list(path.relative_to(root_dir).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


class ImportCycleDetector:
    """Detecta ciclos de dependencia entre modulos internos via busca DFS."""

    def __init__(self, graph: dict[str, set[str]]) -> None:
        """Armazena o grafo dirigido de imports entre modulos locais.

        Args:
            graph: Mapa modulo -> conjunto de modulos locais importados.
        """
        self._graph = graph
        self._state: dict[str, int] = {}
        self._cycles: list[list[str]] = []

    def find_cycles(self) -> list[list[str]]:
        """Executa DFS em todos os nos e retorna os ciclos encontrados.

        Returns:
            Lista de caminhos ciclicos (cada caminho e lista de modulos).
        """
        for module in sorted(self._graph):
            if self._state.get(module, 0) == 0:
                self._visit(module, [])
        return self._cycles

    def _visit(self, node: str, stack: list[str]) -> None:
        """Visita recursivamente dependencias marcando nos ativos para detectar ciclo.

        Args:
            node: Modulo atual.
            stack: Pilha do caminho ativo da DFS.
        """
        self._state[node] = 1
        stack.append(node)
        for dep in sorted(self._graph.get(node, set())):
            self._inspect_edge(dep, stack)
        stack.pop()
        self._state[node] = 2

    def _inspect_edge(self, dep: str, stack: list[str]) -> None:
        """Avalia uma aresta de dependencia registrando ciclo se dep estiver ativo.

        Args:
            dep: Modulo importado.
            stack: Pilha atual da DFS.
        """
        status = self._state.get(dep, 0)
        if status == 1 and dep in stack:
            start = stack.index(dep)
            self._cycles.append(stack[start:] + [dep])
        elif status == 0 and dep in self._graph:
            self._visit(dep, stack)


def collect_project_files(root_dir: pathlib.Path) -> list[pathlib.Path]:
    """Localiza todos os arquivos .py dentro das pastas de producao auditadas.

    Args:
        root_dir: Diretorio raiz do projeto.

    Returns:
        Lista ordenada de arquivos Python.
    """
    files: list[pathlib.Path] = []
    for folder in AUDIT_ROOTS:
        target = root_dir / folder
        if target.exists():
            files.extend(sorted(target.rglob("*.py")))
    return files


def run_audit(root_dir: pathlib.Path = ROOT_DIR) -> tuple[list[AuditViolation], int, int]:
    """Executa auditoria completa de arquivos e grafo de imports do projeto.

    Args:
        root_dir: Raiz do projeto a auditar.

    Returns:
        Tupla (violacoes, total_arquivos, total_funcoes).
    """
    files = collect_project_files(root_dir)
    violations: list[AuditViolation] = []
    graph: dict[str, set[str]] = {}
    total_fns = 0
    for path in files:
        total_fns += _audit_file_into(path, root_dir, violations, graph)
    return _append_cycles(violations, graph), len(files), total_fns


def _audit_file_into(
    path: pathlib.Path,
    root_dir: pathlib.Path,
    violations: list[AuditViolation],
    graph: dict[str, set[str]],
) -> int:
    """Audita um arquivo individual registrando violacoes e arestas de import.

    Args:
        path: Caminho do arquivo Python.
        root_dir: Raiz do projeto.
        violations: Lista acumuladora de violacoes.
        graph: Grafo acumulador de imports.

    Returns:
        Quantidade de funcoes/metodos auditados no arquivo.
    """
    auditor = FileAstAuditor(path, root_dir)
    found, fn_count = auditor.audit()
    violations.extend(found)
    graph[path_to_module(path, root_dir)] = {m for m, _ in collect_imported_modules(auditor.tree)}
    return fn_count


def _append_cycles(
    violations: list[AuditViolation],
    graph: dict[str, set[str]],
) -> list[AuditViolation]:
    """Filtra arestas para modulos locais e registra eventuais imports circulares.

    Args:
        violations: Lista acumulada de violacoes.
        graph: Grafo bruto de imports.

    Returns:
        Lista final de violacoes incluindo ciclos detectados.
    """
    local_graph = {mod: deps & graph.keys() for mod, deps in graph.items()}
    for cycle in ImportCycleDetector(local_graph).find_cycles():
        chain = " -> ".join(cycle)
        violations.append(AuditViolation("circular_import", cycle[0], chain))
    return violations


def main() -> int:
    """Imprime relatorio da auditoria AST e retorna codigo de saida 0 ou 1.

    Returns:
        0 se nenhuma violacao foi encontrada, 1 caso contrario.
    """
    violations, file_count, fn_count = run_audit(ROOT_DIR)
    print(f"Arquivos auditados: {file_count} | Funcoes/metodos: {fn_count}")
    for item in violations:
        print(f"[FAIL] ({item.category}) {item.location}: {item.detail}")
    status = "PASS" if not violations else f"FAIL ({len(violations)} violacoes)"
    print(f"AUDITORIA AST: {status}")
    return 0 if not violations else 1


if __name__ == "__main__":
    sys.exit(main())
