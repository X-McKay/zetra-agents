"""The observations a session keeps: one file for each attempt, named for its check and
the hash of its bytes, and read back only when it is exactly what was written."""

import hashlib
import json
import re
from pathlib import Path

from db_admin.strict import InvalidResult, json_object, timestamp

MAX_EVIDENCE = 32
EVIDENCE_NAME = re.compile(r"(instance|connections|database_stats|blocking)-[a-f0-9]{64}\.json")


class EvidenceStore:
    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.directory = workspace / "evidence"

    def files(self) -> list[Path]:
        if self.directory.is_symlink():
            raise ValueError("Unsafe evidence directory")
        files = sorted(self.directory.glob("*.json"))
        if len(files) > MAX_EVIDENCE or any(
            not EVIDENCE_NAME.fullmatch(p.name) or p.is_symlink() for p in files
        ):
            raise ValueError("Unexpected evidence files")
        return files

    def full(self) -> bool:
        return len(self.files()) >= MAX_EVIDENCE

    def save(self, record: dict) -> dict:
        files = self.files()
        if len(files) >= MAX_EVIDENCE:
            return {"status": "unavailable", "error": "evidence_limit"}
        record["observation_index"] = len(files) + 1
        raw = json.dumps(record, sort_keys=True, indent=2).encode()
        name = record["check"] + "-" + hashlib.sha256(raw).hexdigest() + ".json"
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / name).open("xb") as output:
            output.write(raw)
        return {**record, "evidence": "evidence/" + name}

    def latest(self, files: list[Path]) -> dict[str, tuple[dict, Path]]:
        """The newest record of each check among `files`. Raises when a file is not
        what `save` wrote; the caller turns that into `invalid_evidence`."""
        latest, indices = {}, set()
        for path in files:
            if path.stat().st_size > 24000:
                raise InvalidResult()
            raw = path.read_bytes()
            if not path.stem.endswith(hashlib.sha256(raw).hexdigest()):
                raise InvalidResult()
            record = json_object(raw.decode())
            if (
                set(record)
                != {
                    "schema",
                    "check",
                    "collected_at",
                    "status",
                    "rows",
                    "error",
                    "unknowns",
                    "observation_index",
                }
                or record["schema"] != "db-admin-observation-v1"
                or record["check"] != EVIDENCE_NAME.fullmatch(path.name).group(1)
                or type(record["observation_index"]) is not int
                or not 1 <= record["observation_index"] <= MAX_EVIDENCE
                or record["observation_index"] in indices
                or not isinstance(record["rows"], list)
                or len(record["rows"]) > 16
                or not isinstance(record["unknowns"], list)
                or record["status"] not in {"available", "unavailable"}
                or (record["status"] == "available" and record["error"] is not None)
                or (
                    record["status"] == "unavailable"
                    and (
                        record["rows"] != []
                        or record["error"] not in {"invalid_result", "mcp_unavailable"}
                    )
                )
            ):
                raise InvalidResult()
            timestamp(record["collected_at"])
            indices.add(record["observation_index"])
            check = record["check"]
            if (
                check not in latest
                or record["observation_index"] > latest[check][0]["observation_index"]
            ):
                latest[check] = (record, path)
        return latest
