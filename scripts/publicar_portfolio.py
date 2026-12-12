"""Gera a copia publica do repositorio com o historico limpo.

Clona uma branch do repositorio privado numa pasta temporaria, reescreve o
historico com git-filter-repo e confere o resultado antes de qualquer envio:

- autor e committer com e-mail pessoal passam para o noreply do GitHub;
- textos sensiveis sao substituidos em todas as versoes e mensagens;
- os caminhos listados em privado/caminhos-removidos.txt saem de todos os
  commits (mapa de acessos e inventario da VPS);
- versoes antigas de prints com dados internos viram a versao com tarja.

As regras ficam em privado/, fora do Git, porque contem os valores a remover.
O resultado e deterministico: rodar de novo sobre a mesma base gera os mesmos
commits, e o envio ao repositorio publico e um fast-forward.

Uso:
  python scripts/publicar_portfolio.py --branch main            # so gera e confere
  python scripts/publicar_portfolio.py --branch main --push URL  # gera, confere e envia
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = MAILMAP = BLOBS = REDACTED = PATHS = Path()


def configure(private: Path) -> None:
    global RULES, MAILMAP, BLOBS, REDACTED, PATHS
    RULES = private / "regras-publicacao.txt"
    MAILMAP = private / "mailmap-publicacao.txt"
    BLOBS = private / "blobs-print-original.txt"
    REDACTED = private / "print-wazuh-5710-oculto.jpg"
    PATHS = private / "caminhos-removidos.txt"
REMOVED_PATHS: list[str] = []


def run(*args, cwd=None, capture=False):
    result = subprocess.run(args, cwd=cwd, check=True, text=True, capture_output=capture)
    return result.stdout if capture else ""


def forbidden_patterns():
    patterns = []
    for line in RULES.read_text(encoding="utf-8").splitlines():
        if "==>" not in line:
            continue
        source = line.split("==>", 1)[0]
        kind, _, value = source.partition(":")
        patterns.append(re.compile(value if kind == "regex" else re.escape(value)))
    return patterns


def verify(repo: Path) -> list[str]:
    problems = []
    identities = run("git", "log", "--all", "--format=%ae%n%ce", cwd=repo, capture=True)
    messages = run("git", "log", "--all", "--format=%B", cwd=repo, capture=True)
    for pattern in forbidden_patterns():
        if pattern.search(identities) or pattern.search(messages):
            problems.append(f"metadados contem {pattern.pattern}")
    commits = run("git", "rev-list", "--all", cwd=repo, capture=True).split()
    for path in REMOVED_PATHS:
        if run("git", "log", "--all", "--format=%h", "--", path, cwd=repo, capture=True).strip():
            problems.append(f"{path} ainda existe no historico")
    regex = "|".join(f"({p.pattern})" for p in forbidden_patterns())
    for commit in commits:
        found = subprocess.run(["git", "grep", "-lE", regex, commit], cwd=repo, text=True, capture_output=True)
        if found.stdout.strip():
            problems.append(f"{commit[:8]}: {found.stdout.split()[0]}")
            break
    blobs = set(BLOBS.read_text(encoding="utf-8").split())
    objects = run("git", "rev-list", "--all", "--objects", cwd=repo, capture=True)
    if any(line.split()[0] in blobs for line in objects.splitlines()):
        problems.append("versao original de print ainda presente")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--branch", default="main")
    parser.add_argument("--push", metavar="URL")
    parser.add_argument("--filter-repo", default="git-filter-repo")
    parser.add_argument("--keep", action="store_true", help="mantem a pasta temporaria")
    parser.add_argument("--privado", type=Path, default=ROOT / "privado", help="pasta com as regras")
    parser.add_argument("--origem", type=Path, default=ROOT, help="repositorio de onde clonar")
    args = parser.parse_args()
    configure(args.privado)

    for required in (RULES, MAILMAP, BLOBS, REDACTED, PATHS):
        if not required.is_file():
            print(f"Falta {required}", file=sys.stderr)
            return 2
    REMOVED_PATHS.extend(line.strip() for line in PATHS.read_text(encoding="utf-8").splitlines() if line.strip())
    if not REMOVED_PATHS:
        print(f"{PATHS} esta vazio", file=sys.stderr)
        return 2

    work = Path(tempfile.mkdtemp(prefix="velar-publico-"))
    repo = work / "repo"
    try:
        run("git", "clone", "--quiet", "--no-local", "--single-branch", "--branch", args.branch, str(args.origem), str(repo))
        run("git", "branch", "-m", "main", cwd=repo)
        blob_callback = (
            f"if blob.original_id.decode() in {sorted(set(BLOBS.read_text(encoding='utf-8').split()))!r}:\n"
            f"    blob.data = open({str(REDACTED)!r}, 'rb').read()\n"
        )
        command = [args.filter_repo, "--force", "--quiet", "--mailmap", str(MAILMAP),
                   "--replace-text", str(RULES), "--replace-message", str(RULES),
                   "--blob-callback", blob_callback]
        for path in REMOVED_PATHS:
            command += ["--path", path]
        command.append("--invert-paths")
        run(*command, cwd=repo)

        problems = verify(repo)
        count = run("git", "rev-list", "--count", "HEAD", cwd=repo, capture=True).strip()
        head = run("git", "rev-parse", "--short", "HEAD", cwd=repo, capture=True).strip()
        if problems:
            print("Verificacao falhou:", *problems, sep="\n  ", file=sys.stderr)
            return 1
        print(f"Historico limpo: {count} commits, HEAD {head}")
        if args.push:
            run("git", "push", "--quiet", args.push, "main:main", cwd=repo)
            print(f"Enviado para {args.push}")
        if args.keep:
            print(f"Copia em {repo}")
        return 0
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
