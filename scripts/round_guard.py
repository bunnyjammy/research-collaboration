"""Track one bounded research review cycle. Requires Python 3.11+."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid


REVIEW_LIMIT = 3
REPAIR_LIMIT = 2


class GuardError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise GuardError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_state(path, state):
    with tempfile.NamedTemporaryFile(
        dir=path.parent, encoding="utf-8", mode="w", delete=False
    ) as temporary:
        try:
            json.dump(state, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        except BaseException:
            temporary.close()
            Path(temporary.name).unlink()
            raise
    try:
        os.replace(temporary.name, path)
    finally:
        Path(temporary.name).unlink(missing_ok=True)


@contextmanager
def cycle_lock(directory):
    # Keep the lock file and let the OS release its lock if the process exits.
    with (directory / "rounds.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise GuardError("Another command owns this cycle lock.") from exc
        else:
            import fcntl

            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise GuardError("Another command owns this cycle lock.") from exc
        yield


def sha256(path):
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    after = path.stat()
    require(
        (before.st_size, before.st_mtime_ns, before.st_ino)
        == (after.st_size, after.st_mtime_ns, after.st_ino),
        f"File changed during hashing: {path}",
    )
    return digest


def workspace_file(root, name):
    path = Path(name)
    require(not path.anchor and ".." not in path.parts, f"Expected a workspace-relative path: {name}")
    resolved = (root / path).resolve()
    require(resolved.is_relative_to(root) and resolved != root, f"Path escapes workspace: {name}")
    return resolved


def snapshot(state, cycle):
    root = Path(state["root"])
    require(
        sha256(workspace_file(root, state["contract"])) == state["contract_hash"],
        "The frozen research contract changed.",
    )
    require(
        sha256(workspace_file(root, state["scope"])) == state["scope_hash"],
        "The frozen evidence-path list changed.",
    )
    inputs = {}
    seen = set()
    for name in state["files"]:
        path = workspace_file(root, name)
        require(not path.is_relative_to(cycle), f"Evidence overlaps cycle state: {name}")
        require(path not in seen, f"Duplicate evidence path: {name}")
        seen.add(path)
        require(not path.exists() or path.is_file(), f"Evidence must be a file: {name}")
        inputs[name] = sha256(path) if path.is_file() else None
    bound = [state["contract_hash"], state["scope_hash"], inputs]
    return hashlib.sha256(json.dumps(bound, sort_keys=True).encode("utf-8")).hexdigest()


def nonempty(record, key):
    value = record.get(key)
    require(isinstance(value, str) and bool(value.strip()), f"Missing or invalid {key}.")
    return value


def valid_review(result, previous):
    verdict = nonempty(result, "verdict")
    require(verdict in {"approve", "approve_with_notes", "needs_fix", "hold", "stop"}, "Unknown verdict.")
    nonempty(result, "reason")
    require(isinstance(result.get("findings"), list), "findings must be a list.")
    findings = {}
    for finding in result["findings"]:
        require(isinstance(finding, dict), "Each finding must be an object.")
        identity = nonempty(finding, "id")
        require(re.fullmatch(r"F[1-9][0-9]*", identity) and identity not in findings, f"Invalid or repeated finding ID: {identity}")
        require(finding.get("severity") in {"BLOCKER", "CRITICAL"}, f"Invalid finding severity: {identity}")
        status = nonempty(finding, "status")
        require(status in {"confirmed", "closed", "reopened", "needs_human"}, f"Invalid finding status: {identity}")
        for field in ("claim", "location", "trigger", "impact", "evidence"):
            nonempty(finding, field)
        old = previous.get(identity)
        if old is None:
            require(status in {"confirmed", "needs_human"}, f"Missing finding history: {identity}")
        else:
            require(finding["claim"] == old["claim"], f"Finding changed claim identity: {identity}")
            if status == "reopened":
                require(
                    old["status"] == "closed" and nonempty(finding, "new_evidence") != old["evidence"],
                    f"Reopening requires distinct evidence and a closed finding: {identity}",
                )
            elif old["status"] == "closed":
                require(status == "closed", f"Use reopened for new evidence on a closed finding: {identity}")
        if status in {"confirmed", "reopened"}:
            nonempty(finding, "action")
        findings[identity] = finding
    require(previous.keys() <= findings.keys(), "Prior finding IDs must be carried forward.")

    notes = result.get("notes", [])
    require(isinstance(notes, list), "notes must be a list.")
    for note in notes:
        require(isinstance(note, dict) and note.get("severity") in {"MINOR", "SUGGESTION"}, "Invalid advisory.")
        nonempty(note, "message")
    actionable = any(finding["status"] in {"confirmed", "reopened"} for finding in findings.values())
    disputed = any(finding["status"] == "needs_human" for finding in findings.values())
    if verdict in {"approve", "approve_with_notes"}:
        require(not actionable and not disputed, "Approval has unresolved findings.")
        require((verdict == "approve_with_notes") == bool(notes), "Approval and notes are inconsistent.")
    if verdict == "needs_fix":
        require(actionable and not disputed, "Repair requires a confirmed finding and no unresolved dispute.")
    return findings


def valid_repair(result, findings):
    nonempty(result, "summary")
    responses = result.get("responses")
    require(isinstance(responses, list), "responses must be a list.")
    outstanding = {key for key, row in findings.items() if row["status"] in {"confirmed", "reopened"}}
    for response in responses:
        require(isinstance(response, dict), "Each repair response must be an object.")
        identity = nonempty(response, "id")
        require(identity in outstanding, f"Unexpected or duplicate response: {identity}")
        require(response.get("position") in {"fixed", "disputed"}, f"Invalid response position: {identity}")
        nonempty(response, "reason")
        nonempty(response, "evidence")
        outstanding.remove(identity)
    require(not outstanding, "Repair response omits an actionable finding.")


def init(args, cycle):
    root = Path(args.root).resolve()
    require(cycle.is_relative_to(root) and cycle != root, "Cycle directory must be within the workspace.")
    scope_path = workspace_file(root, args.scope)
    contract_path = workspace_file(root, args.contract)
    require(
        not any(path.is_relative_to(cycle) for path in (scope_path, contract_path)),
        "Contract and scope must be outside the cycle directory.",
    )
    scope = read_json(scope_path)
    require(
        isinstance(scope, list) and scope and all(isinstance(name, str) and name.strip() for name in scope),
        "Scope must be a nonempty JSON list of workspace-relative file paths.",
    )
    require(contract_path.read_text(encoding="utf-8-sig").strip(), "Research contract is empty.")
    state = {
        "root": str(root), "item": args.item, "gate": args.gate,
        "contract": args.contract, "contract_hash": sha256(contract_path),
        "scope": args.scope, "scope_hash": sha256(scope_path), "files": scope,
        "status": "ready_to_review", "active": None, "anchor": None, "findings": {},
        "history": [], "reviews": 0, "repairs": 0,
    }
    snapshot(state, cycle)
    return state


def start(args, state, cycle):
    require(state["active"] is None, "An action is already in flight. Resolve it before starting another.")
    status = state["status"]
    require(status not in {"tripped", "stopped"}, "Cycle is terminal. A user decision is required.")
    digest = snapshot(state, cycle)
    stale = state["anchor"] is not None and digest != state["anchor"]
    if args.kind == "review":
        require(status == "ready_to_review" or stale, "Review requires a new proposal, repair response, or changed evidence.")
        require(state["reviews"] < REVIEW_LIMIT, "Review budget is exhausted.")
        state["reviews"] += 1
    else:
        require(status == "ready_to_repair" and not stale, "Repair requires a current needs_fix review.")
        require(state["repairs"] < REPAIR_LIMIT, "Repair budget is exhausted.")
        state["repairs"] += 1
    state["active"] = {
        "id": uuid.uuid4().hex, "kind": args.kind, "backend": args.backend,
        "started": datetime.now(timezone.utc).isoformat(), "digest": digest,
    }


def finish(args, state, cycle):
    active = state["active"]
    require(active and args.id == active["id"], "Action ID does not match the in-flight action.")
    failure = args.fail
    result = None
    digest = None
    status = "ready_to_review"
    try:
        digest = snapshot(state, cycle)
    except (OSError, GuardError) as exc:
        failure = f"Evidence snapshot unavailable: {exc}"
        status = "stopped"
    if active["kind"] == "review" and digest != active["digest"] and not failure:
        failure = "Evidence changed during review. The report is stale."
    if not failure:
        try:
            result = read_json(args.result)
            require(isinstance(result, dict), "A result must be a JSON object.")
            nonempty(result, "source")
            if active["kind"] == "review":
                state["findings"] = valid_review(result, state["findings"])
                status = {
                    "approve": "approved", "approve_with_notes": "approved",
                    "needs_fix": "ready_to_repair", "hold": "hold", "stop": "stopped",
                }[result["verdict"]]
            else:
                valid_repair(result, state["findings"])
                if any(row["position"] == "fixed" for row in result["responses"]):
                    require(digest != active["digest"], "A reported fix has no changed evidence in scope.")
        except (OSError, ValueError, TypeError) as exc:
            failure = f"Invalid result: {exc}"
            result = None
    if state["reviews"] >= REVIEW_LIMIT and status not in {"approved", "stopped"}:
        status = "tripped"
    if status == "ready_to_repair" and state["repairs"] >= REPAIR_LIMIT:
        status = "tripped"
    state["status"] = status
    state["anchor"] = digest if result and active["kind"] == "review" else None
    state["history"].append({
        **active, "finished": datetime.now(timezone.utc).isoformat(),
        "end_digest": digest, "failure": failure, "result": result, "status": status,
    })
    state["active"] = None
    return 2 if failure else 0


def overview(state, cycle):
    summary = {
        key: state[key] for key in ("item", "gate", "status", "reviews", "repairs", "active")
    }
    summary["review_limit"] = REVIEW_LIMIT
    summary["repair_limit"] = REPAIR_LIMIT
    if state["history"]:
        summary["last"] = state["history"][-1]
    if state["anchor"]:
        try:
            fresh = state["anchor"] == snapshot(state, cycle)
        except (OSError, GuardError):
            fresh = False
        summary["current_evidence"] = fresh
        if not fresh and not state["active"] and state["reviews"] >= REVIEW_LIMIT and state["status"] == "approved":
            summary["status"] = "tripped"
    summary["approval_current"] = (
        state["status"] == "approved" and not state["active"] and summary.get("current_evidence", False)
    )
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cycle", required=True, type=Path, help="One gate directory for one work item.")
    commands = cli.add_subparsers(dest="command", required=True)
    create = commands.add_parser("init")
    create.add_argument("--root", default=".")
    create.add_argument("--item", required=True)
    create.add_argument("--gate", required=True, choices=("selection", "experiment-plan", "paper"))
    create.add_argument("--contract", required=True)
    create.add_argument("--scope", required=True)
    begin = commands.add_parser("start")
    begin.add_argument("kind", choices=("review", "repair"))
    begin.add_argument("--backend", required=True, help="Name the real backend or authorized local executor.")
    end = commands.add_parser("finish")
    end.add_argument("id")
    receipt = end.add_mutually_exclusive_group(required=True)
    receipt.add_argument("--result", type=Path)
    receipt.add_argument("--fail")
    commands.add_parser("status")
    args = cli.parse_args()
    cycle = args.cycle.resolve()
    path = cycle / "rounds.json"
    try:
        if args.command == "init":
            initial = init(args, cycle)
            cycle.mkdir(parents=True, exist_ok=True)
        with cycle_lock(cycle):
            exit_code = 0
            if args.command == "init":
                require(not path.exists(), "Cycle already exists. Resume it without reinitializing.")
                state = initial
            else:
                state = read_json(path)
            if args.command == "start":
                start(args, state, cycle)
            if args.command == "finish":
                if args.fail is not None:
                    require(args.fail.strip(), "Provide a failure reason.")
                exit_code = finish(args, state, cycle)
            if args.command != "status":
                write_state(path, state)
            print(json.dumps(overview(state, cycle), ensure_ascii=True, indent=2))
            return exit_code
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
