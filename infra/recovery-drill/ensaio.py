"""VELAR SEC-03: fases 4 e 5 do ensaio de reconstrucao, na VM descartavel.

Le o repositorio Restic no B2, mede o RPO (idade do ultimo snapshot e maior
intervalo entre snapshots), restaura o ultimo snapshot, sobe portal, site e API
em containers isolados e registra o tempo de cada fase. Reaproveita os
validadores de scripts/recovery, os mesmos do ensaio de 23/11/2026.

As credenciais sao pedidas uma vez, sem eco, e nunca vao para disco, log ou
argumento de linha de comando. O resultado (sem segredos) fica em
/root/velar-ensaio-resultado.json.
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

RECOVERY = Path(__file__).resolve().parents[2] / "scripts" / "recovery"
RESULT = Path("/root/velar-ensaio-resultado.json")
SNAPSHOT_PATH = re.compile(r"/var/backups/velar/(\d{8}T\d{6}Z)")
WINDOW_DAYS = 14


def utc_now():
    return datetime.now(timezone.utc)


def parse_restic_time(value):
    # O Restic grava nanossegundos; o Python aceita no maximo microssegundos.
    trimmed = re.sub(r"(\.\d{6})\d+", r"\1", value).replace("Z", "+00:00")
    return datetime.fromisoformat(trimmed).astimezone(timezone.utc)


def analyze_snapshots(snapshots, now, stamp=None):
    """Resume os snapshots do repositorio para o RPO e para a retencao."""
    if not snapshots:
        raise RuntimeError("O repositorio nao tem nenhum snapshot.")
    items = []
    for snapshot in snapshots:
        stamps = {match[1] for path in snapshot.get("paths", []) if (match := SNAPSHOT_PATH.fullmatch(path))}
        items.append((parse_restic_time(snapshot["time"]), snapshot["id"], stamps))
    items.sort()
    times = [item[0] for item in items]
    recent = [moment for moment in times if moment >= now - timedelta(days=WINDOW_DAYS)]
    gaps = [(later - earlier).total_seconds() / 3600 for earlier, later in zip(recent, recent[1:])]
    newest_time, newest_id, newest_stamps = items[-1]
    if stamp:
        newest_stamps = {stamp}
    if len(newest_stamps) != 1:
        raise RuntimeError("O ultimo snapshot nao aponta para exatamente uma pasta de backup datada.")
    return {
        "snapshots": len(items),
        "mais_antigo_utc": times[0].isoformat(),
        "ultimo_id": newest_id,
        "ultimo_utc": newest_time.isoformat(),
        "ultima_pasta": next(iter(newest_stamps)),
        "idade_ultimo_h": round((now - newest_time).total_seconds() / 3600, 2),
        "snapshots_14_dias": len(recent),
        "maior_intervalo_14_dias_h": round(max(gaps), 2) if gaps else None,
        "semanas_distintas": len({moment.isocalendar()[:2] for moment in times}),
        "meses_distintos": len({(moment.year, moment.month) for moment in times}),
    }


def mark(marks, phase, started):
    marks.append({"fase": phase, "utc": utc_now().isoformat(), "s_desde_inicio": round(monotonic() - started, 2)})
    print(f"MARCO {phase} +{marks[-1]['s_desde_inicio']} s", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Fases 4 e 5 do ensaio de reconstrucao da SEC-03")
    parser.add_argument("--repository", required=True, help="Repositorio Restic no B2 (endpoint S3 e prefixo velar-production)")
    parser.add_argument("--restic", default="restic")
    parser.add_argument("--backup-stamp", help="Pasta datada do ultimo snapshot, se o caminho dele nao a mostrar")
    args = parser.parse_args()
    if args.backup_stamp and not re.fullmatch(r"\d{8}T\d{6}Z", args.backup_stamp):
        parser.error("Use a pasta UTC do backup, como 20261212T062216Z.")

    if os.geteuid() != 0 or not sys.stdin.isatty():
        parser.error("Rode com sudo, num terminal interativo da VM do ensaio.")
    sys.path.insert(0, str(RECOVERY))
    # Importado depois do sys.path; o validador do portal le VELAR_PORTAL_IMAGE ao ser importado.
    import validate_b2_workstation_restore as b2
    from validate_site_restore import require_site_images, validate_site

    repository = re.fullmatch(b2.B2_REPOSITORY, args.repository)
    if not repository:
        parser.error("Use o endpoint S3 HTTPS do B2 com o prefixo velar-production.")
    endpoint, region, bucket = repository.groups()
    b2.check_docker_prerequisites()
    require_site_images()

    env = {key: value for key, value in os.environ.items() if not key.upper().startswith(("RESTIC_", "AWS_", "B2_"))}
    env["AWS_ACCESS_KEY_ID"] = b2.prompt_credential("ID da chave de leitura do B2: ")
    env["AWS_SECRET_ACCESS_KEY"] = b2.prompt_credential("Chave de leitura do B2: ")
    env["RESTIC_PASSWORD"] = b2.prompt_credential("Senha do repositorio Restic: ")

    marks = []
    started = monotonic()
    mark(marks, "inicio-fase4-dados", started)
    b2.verify_b2_key(env["AWS_ACCESS_KEY_ID"], env["AWS_SECRET_ACCESS_KEY"], endpoint, bucket)
    env["AWS_DEFAULT_REGION"] = region
    listing = subprocess.run(
        [args.restic, "--repo", args.repository, "--no-lock", "--no-cache", "snapshots", "--json"],
        env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if listing.returncode:
        raise RuntimeError(f"Restic nao listou os snapshots. {b2.restic_error_hint(listing.stderr)}")
    rpo = analyze_snapshots(json.loads(listing.stdout), utc_now(), args.backup_stamp)
    print("RPO " + json.dumps(rpo, ensure_ascii=False), flush=True)

    with TemporaryDirectory(prefix="velar-ensaio-") as scratch:
        target = Path(scratch)
        snapshot_dir = f"/var/backups/velar/{rpo['ultima_pasta']}"
        b2.restore_databases(args.restic, args.repository, rpo["ultimo_id"], snapshot_dir, target, env)
        mark(marks, "fim-fase4-dados", started)
        mark(marks, "inicio-fase5-servicos", started)
        work = target / "public-services"
        work.mkdir()
        b2.restore_public_components(args.restic, args.repository, rpo["ultimo_id"], snapshot_dir, target, work, env)
        del env
        subprocess.run([sys.executable, str(b2.VALIDATOR), "--backup-dir", str(target)], check=True)
        validate_site(work, target / "leads.sqlite3")
        mark(marks, "fim-fase5-servicos", started)

    result = {"rpo": rpo, "marcos": marks, "portal_image": os.environ.get("VELAR_PORTAL_IMAGE", "")}
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    RESULT.chmod(0o600)
    print(f"ENSAIO_OK resultado={RESULT}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired, EOFError) as exc:
        sys.exit(f"ENSAIO_FALHOU: {exc}")
