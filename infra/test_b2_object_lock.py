"""Exercise Restic 0.16.4 against a dedicated Backblaze B2 test bucket."""

import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import warnings
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


LAB_BUCKET = re.compile(r"velar-object-lock-lab-[a-z0-9][a-z0-9-]{3,39}\Z")
REPO_OBJECT = re.compile(r"(?:config|(?:keys|snapshots|index)/[0-9a-f]{64}|data/[0-9a-f]{2}/[0-9a-f]{64})\Z")
CAPABILITIES = {"listBuckets", "listFiles", "readFiles", "writeFiles", "deleteFiles"}


class LabError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def require(condition, message):
    if not condition:
        raise LabError(message)


def trusted_endpoint(value):
    parsed = urlsplit(value)
    require(parsed.scheme == "https" and parsed.hostname and parsed.hostname.endswith(".backblazeb2.com")
            and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment,
            "Unexpected Backblaze endpoint.")
    return value.rstrip("/")


def b2_request(base, endpoint, auth, params=None, binary=False, *, body=None):
    url = trusted_endpoint(base) + "/b2api/v4/" + endpoint
    if params:
        url += "?" + urlencode(params)
    headers = {"Authorization": auth}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    try:
        request = Request(url, data=data, headers=headers)
        with build_opener(NoRedirect).open(request, timeout=30) as response:
            return (response.read(), response.headers) if binary else json.load(response)
    except HTTPError as error:
        raise LabError(f"{endpoint} returned HTTP {error.code}.") from None
    except (URLError, TimeoutError):
        raise LabError(f"{endpoint} could not be reached.") from None


def current_versions(rows):
    newest = {}
    for row in rows:
        newest.setdefault(row["fileName"], row)
    return newest


def protected(row):
    retention = row.get("fileRetention") or {}
    policy = retention.get("value") or {}
    return bool(retention.get("isClientAuthorizedToRead") and policy.get("mode") in {"governance", "compliance"}
                and (policy.get("retainUntilTimestamp") or 0) > time.time() * 1000)


def verify_delete_blocked(api, token, version):
    url = trusted_endpoint(api) + "/b2api/v4/b2_delete_file_version"
    payload = json.dumps({"fileName": version["fileName"], "fileId": version["fileId"], "bypassGovernance": False}).encode()
    request = Request(url, data=payload, headers={"Authorization": token, "Content-Type": "application/json"})
    try:
        with build_opener(NoRedirect).open(request, timeout=30):
            pass
    except HTTPError as error:
        response = json.load(error)
        require(error.code in {401, 403} and response.get("code") == "access_denied",
                f"Expected an Object Lock denial during the synthetic deletion probe. Got HTTP {error.code}.")
        return
    except (URLError, TimeoutError):
        raise LabError("Synthetic deletion probe could not be completed.") from None
    raise LabError("A synthetic version was deleted. Object Lock did not protect it.")


def restic(args, env, cwd):
    try:
        result = subprocess.run(args, env=env, cwd=cwd, capture_output=True, encoding="utf-8", timeout=150, check=False)
    except subprocess.TimeoutExpired:
        raise LabError(f"Restic {args[1]} timed out.") from None
    require(result.returncode == 0, f"Restic {args[1]} failed (exit {result.returncode}).")
    return result.stdout


def run_lab(bucket, executable, key_id, key_secret, console_retention_confirmed):
    basic = "Basic " + base64.b64encode(f"{key_id}:{key_secret}".encode()).decode()
    auth = b2_request("https://api.backblazeb2.com", "b2_authorize_account", basic)
    access = auth["apiInfo"]["storageApi"]
    allowed = access["allowed"]
    buckets = allowed.get("buckets") or []
    require(len(buckets) == 1 and buckets[0]["name"] == bucket, "Key must be limited to the exact lab bucket.")
    caps = set(allowed.get("capabilities") or [])
    require(CAPABILITIES <= caps and "bypassGovernance" not in caps, "Lab key lacks required scoped access or can bypass Governance.")
    require(not allowed.get("namePrefix"), "This run uses a unique prefix and requires a key scoped to the lab bucket.")
    token, api = auth["authorizationToken"], access["apiUrl"]
    bucket_id = buckets[0]["id"]
    details = b2_request(api, "b2_list_buckets", token, body={"accountId": auth["accountId"], "bucketId": bucket_id})["buckets"]
    require(len(details) == 1 and details[0]["bucketId"] == bucket_id and details[0]["bucketType"] == "allPrivate", "Expected a private lab bucket.")
    lock = details[0].get("fileLockConfiguration") or {}
    config = lock.get("value") or {}
    retention = config.get("defaultRetention") or {}
    period = retention.get("period") or {}
    if lock.get("isClientAuthorizedToRead"):
        require(config.get("isFileLockEnabled") and retention.get("mode") in {"governance", "compliance"}
                and period.get("duration") == 1 and period.get("unit") == "days", "Expected Object Lock with 1-day retention.")
    else:
        require(console_retention_confirmed, "Verify Object Lock and 1-day retention in the lab bucket console before running with this key.")
    prefix = "restic-lab-" + secrets.token_hex(8) + "/"

    def versions():
        params = {"bucketId": bucket_id, "prefix": prefix, "maxFileCount": 1000}
        page = b2_request(api, "b2_list_file_versions", token, params)
        require(not page.get("nextFileName"), "Lab version inventory exceeded its size bound.")
        rows = page["files"]
        require(all(row["fileName"].startswith(prefix) for row in rows), "Unexpected prefix returned by Backblaze.")
        return rows

    def check_locks(rows):
        locks = [row for name, row in current_versions(rows).items() if name.removeprefix(prefix).startswith(("locks/", "lock/"))]
        require(locks and all(row["action"] == "hide" for row in locks), "A Restic lock is still visible or no hide marker was recorded.")

    require(not versions(), "Lab prefix is already in use.")
    endpoint = trusted_endpoint(access["s3ApiUrl"])
    repo = f"s3:{endpoint}/{bucket}/{prefix.rstrip('/')}"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AWS_", "RESTIC_", "B2_"))}
    with tempfile.TemporaryDirectory(prefix="velar-b2-object-lock-") as temp:
        workspace = Path(temp)
        cache = workspace / "cache"
        password = secrets.token_urlsafe(32)
        env.update(AWS_ACCESS_KEY_ID=key_id, AWS_SECRET_ACCESS_KEY=key_secret, RESTIC_PASSWORD=password, RESTIC_CACHE_DIR=str(cache))

        def operation(repository, command, *args):
            return restic([executable, command, "-r", str(repository), *args], env, workspace)

        fixture = workspace / "fixture"
        fixture.mkdir()
        source = fixture / "synthetic.bin"
        old_data = hashlib.shake_256(b"VELAR synthetic snapshot A").digest(256 * 1024)
        new_data = hashlib.shake_256(b"VELAR synthetic snapshot B").digest(256 * 1024)
        print("Dedicated B2 lab verified. Running the Restic workflow.", flush=True)
        operation(repo, "init")
        source.write_bytes(old_data)
        operation(repo, "backup", "--host", "velar-object-lock-lab", "--tag", "synthetic", str(fixture))
        first = json.loads(operation(repo, "snapshots", "--json"))[0]["id"]
        check_locks(versions())
        source.write_bytes(new_data)
        operation(repo, "backup", "--force", "--host", "velar-object-lock-lab", "--tag", "synthetic", str(fixture))
        snapshots = json.loads(operation(repo, "snapshots", "--json"))
        require(len(snapshots) == 2, "Expected two distinct lab snapshots.")
        second = next(row["id"] for row in snapshots if row["id"] != first)
        before = versions()
        check_locks(before)
        live = {name.removeprefix(prefix): row for name, row in current_versions(before).items()
                if row["action"] == "upload" and REPO_OBJECT.fullmatch(name.removeprefix(prefix))}
        old_snapshot = f"snapshots/{first}"
        require(old_snapshot in live, "Old snapshot version is missing from the pre-prune inventory.")
        if "readFileRetentions" in caps:
            require(protected(live[old_snapshot]), "Old snapshot version has no active lock.")

        operation(repo, "forget", "--keep-last", "1")
        require([row["id"] for row in json.loads(operation(repo, "snapshots", "--json"))] == [second], "Forget did not preserve exactly the newest snapshot.")
        operation(repo, "prune", "--max-unused", "0")
        operation(repo, "check", "--read-data")
        latest = workspace / "latest"
        operation(repo, "restore", second, "--verify", "--target", str(latest))
        restored = list(latest.rglob("synthetic.bin"))
        require(len(restored) == 1 and restored[0].read_bytes() == new_data, "Restored latest data differed from the synthetic source.")
        after = versions()
        check_locks(after)
        newest = current_versions(after)
        retained_ids = {row["fileId"] for row in after if row["action"] == "upload" and ("readFileRetentions" not in caps or protected(row))}
        hidden = {name for name, old in live.items() if newest.get(prefix + name, {}).get("action") == "hide" and old["fileId"] in retained_ids}
        hidden_packs = sorted(name for name in hidden if name.startswith("data/"))
        require(old_snapshot in hidden and hidden_packs, "Missing hidden snapshot or data pack after prune.")
        if "readFileRetentions" not in caps:
            for name in sorted(hidden):
                verify_delete_blocked(api, token, live[name])
        print("Locks hidden, forget and prune successful, and the latest snapshot restored.", flush=True)

        recovered = workspace / "reconstructed"
        for name, version in live.items():
            data, headers = b2_request(access["downloadUrl"], "b2_download_file_by_id", token, {"fileId": version["fileId"]}, binary=True)
            require(len(data) == version["contentLength"], "Historical version download size mismatch.")
            checksum = headers.get("X-Bz-Content-Sha1")
            if checksum and re.fullmatch(r"[a-f0-9]{40}", checksum):
                require(hashlib.sha1(data).hexdigest() == checksum, "Historical version download checksum mismatch.")
            path = recovered / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        operation(recovered, "check", "--read-data")
        history = workspace / "history"
        operation(recovered, "restore", first, "--verify", "--target", str(history))
        restored = list(history.rglob("synthetic.bin"))
        require(len(restored) == 1 and restored[0].read_bytes() == old_data, "Historical restore differed from the original synthetic source.")
        print(f"PASS: recovered the old snapshot, using version IDs for {len(hidden)} hidden protected objects.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bucket", help="Dedicated private bucket with a velar-object-lock-lab- name")
    parser.add_argument("--restic", default="restic", help="Path to the Restic 0.16.4 executable")
    parser.add_argument("--console-retention-confirmed", action="store_true",
                        help="The lab console shows Object Lock and 1-day retention. Required when the lab key cannot read retention metadata.")
    args = parser.parse_args()
    if not LAB_BUCKET.fullmatch(args.bucket):
        parser.error("Use a dedicated bucket named velar-object-lock-lab-<suffix>.")
    executable = shutil.which(args.restic)
    if not executable:
        parser.error("Restic executable not found.")
    version = restic([executable, "version"], os.environ, None)
    require(version.startswith("restic 0.16.4 "), "Use Restic 0.16.4 to match the VELAR deployment.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key_id = getpass.getpass("Lab application key ID: ").strip()
        key_secret = getpass.getpass("Lab application key secret: ").strip()
    require(key_id and key_secret, "Lab credentials are required.")
    run_lab(args.bucket, executable, key_id, key_secret, args.console_retention_confirmed)


if __name__ == "__main__":
    try:
        main()
    except (LabError, getpass.GetPassWarning) as error:
        raise SystemExit(f"Lab stopped: {error}") from None
