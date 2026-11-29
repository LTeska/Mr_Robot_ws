"""Local transactional approved canon, with explicit trusted operator boundary.

No viewer, LLM or network API. The enclosing application must authenticate the
operator and verify evidence before invoking these private methods.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Any, Iterator

from mr_robot_interfaces.validation import (
    ContractError, MAX_INTEGER, Validator, canonical_bytes, require, strict_loads,
)


@dataclass(frozen=True)
class Evidence:
    """Trusted adapter's verified source; not an interchange record or credential."""

    source_ref: str
    provenance: str
    statement: str
    episode_id: str | None = None


class CanonStore:
    """One character per database; append-only snapshots and proposal audit."""

    def __init__(self, path: Path, validator: Validator) -> None:
        self.path = path
        self.validator = validator
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS revisions (revision INTEGER PRIMARY KEY, "
                       "record BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, "
                       "record BLOB NOT NULL, episode_id TEXT)")

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        db = None
        try:
            db = sqlite3.connect(self.path, isolation_level=None)
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except sqlite3.Error as exc:
            raise ContractError("IO_ERROR", str(exc)) from exc
        finally:
            if db is not None:
                db.close()  # uncommitted changes roll back

    def _state(self, db: sqlite3.Connection, revision: int | None = None) -> dict[str, Any]:
        if revision is None:
            row = db.execute("SELECT record FROM revisions ORDER BY revision DESC LIMIT 1")\
                .fetchone()
        else:
            row = db.execute("SELECT record FROM revisions WHERE revision=?", (revision,))\
                .fetchone()
        require(row is not None, "character revision missing", "NOT_FOUND")
        state = strict_loads(row[0])
        self._validate_state(state)
        return state

    def _validate_state(self, state: dict[str, Any]) -> None:
        self.validator.validate(state)
        require(state["kind"] == "character_state", "expected character state")
        require(all(m["revision"] <= state["state_revision"] for m in state["memories"]),
                "memory revision ahead of state", "CONFLICT")

    def initialize(self, approved_state: dict[str, Any]) -> None:
        """Trusted operator imports a new empty-history approved seed."""
        self._validate_state(approved_state)
        require(approved_state["state_revision"] == 1 and not approved_state["memories"],
                "initialize requires revision one without memories")
        with self._transaction() as db:
            require(db.execute("SELECT 1 FROM revisions LIMIT 1").fetchone() is None,
                    "store already initialized", "CONFLICT")
            db.execute("INSERT INTO revisions VALUES (?, ?)",
                       (1, canonical_bytes(approved_state)))

    def read(self, revision: int | None = None) -> dict[str, Any]:
        """Read an independent validated snapshot, current or historical."""
        with self._transaction() as db:
            return self._state(db, revision)

    def stage(self, proposal: dict[str, Any], evidence: Evidence) -> None:
        """Store a draft with matching independently supplied trusted evidence."""
        self.validator.validate(proposal)
        require(proposal["kind"] == "canon_proposal" and proposal["approval_state"] == "draft",
                "only draft canon proposals can be staged")
        require(isinstance(evidence, Evidence), "trusted evidence required")
        require((proposal["source_ref"], proposal["provenance"], proposal["statement"]) ==
                (evidence.source_ref, evidence.provenance, evidence.statement),
                "proposal/evidence mismatch", "CONFLICT")
        require(evidence.provenance != "screen_history" or bool(evidence.episode_id),
                "screen history requires episode provenance")
        # Validate episode/source shape through a candidate memory before staging.
        with self._transaction() as db:
            state = self._state(db)
            self._check_revision(state, proposal)
            self._next_state(state, proposal, evidence.episode_id)
            require(db.execute("SELECT 1 FROM proposals WHERE id=?",
                               (proposal["proposal_id"],)).fetchone() is None,
                    "duplicate proposal ID", "CONFLICT")
            db.execute("INSERT INTO proposals VALUES (?, ?, ?)",
                       (proposal["proposal_id"], canonical_bytes(proposal), evidence.episode_id))

    @staticmethod
    def _check_revision(state: dict[str, Any], proposal: dict[str, Any]) -> None:
        require(state["character_id"] == proposal["character_id"],
                "character mismatch", "CONFLICT")
        require(state["state_revision"] == proposal["expected_revision"],
                "stale expected revision", "CONFLICT")
        require(state["state_revision"] < MAX_INTEGER, "revision overflow", "CONFLICT")

    def _next_state(self, state: dict[str, Any], proposal: dict[str, Any],
                    episode_id: str | None) -> dict[str, Any]:
        new = deepcopy(state)
        new["state_revision"] += 1
        memory = {"memory_id": proposal["proposal_id"], "statement": proposal["statement"],
                  "provenance": proposal["provenance"], "approval_state": "approved",
                  "revision": new["state_revision"], "event_ref": proposal["source_ref"]}
        if episode_id is not None:
            memory["episode_id"] = episode_id
        new["memories"].append(memory)
        self._validate_state(new)
        return new

    def proposal(self, proposal_id: str) -> dict[str, Any]:
        """Return the complete local review snapshot, not an interchange record.

        Episode identity is explicit even when absent (None). Other provenance
        fields are in the validated proposal. This snapshot is detached from storage.
        """
        with self._transaction() as db:
            proposal, episode_id = self._proposal(db, proposal_id)
            return {"proposal": proposal, "episode_id": episode_id}

    def _proposal(self, db: sqlite3.Connection, proposal_id: str) -> tuple[dict[str, Any], str | None]:
        row = db.execute("SELECT record, episode_id FROM proposals WHERE id=?",
                         (proposal_id,)).fetchone()
        require(row is not None, "proposal missing", "NOT_FOUND")
        proposal = strict_loads(row[0])
        self.validator.validate(proposal)
        require(proposal["kind"] == "canon_proposal", "invalid stored proposal")
        return proposal, row[1]

    def review(self, reviewed_snapshot: dict[str, Any], *, approve: bool) -> dict[str, Any]:
        """Trusted operator reviews the complete staged snapshot; atomic compare-and-swap.

        The caller is the operator boundary, not an authentication implementation.
        A rejection records the decision but does not change approved state.
        """
        require(type(approve) is bool, "explicit operator decision required")
        require(isinstance(reviewed_snapshot, dict) and
                set(reviewed_snapshot) == {"proposal", "episode_id"},
                "complete review snapshot required")
        reviewed_draft = reviewed_snapshot["proposal"]
        reviewed_episode = reviewed_snapshot["episode_id"]
        require(reviewed_episode is None or isinstance(reviewed_episode, str),
                "invalid reviewed episode identity")
        self.validator.validate(reviewed_draft)
        require(reviewed_draft["kind"] == "canon_proposal", "expected canon proposal")
        with self._transaction() as db:
            proposal, episode_id = self._proposal(db, reviewed_draft["proposal_id"])
            require(proposal["approval_state"] == "draft" and proposal == reviewed_draft
                    and episode_id == reviewed_episode,
                    "review does not match pending draft and episode provenance", "CONFLICT")
            state = self._state(db)
            if approve:
                self._check_revision(state, proposal)
                state = self._next_state(state, proposal, episode_id)
                db.execute("INSERT INTO revisions VALUES (?, ?)",
                           (state["state_revision"], canonical_bytes(state)))
            proposal["approval_state"] = "approved" if approve else "rejected"
            self.validator.validate(proposal)
            db.execute("UPDATE proposals SET record=? WHERE id=?",
                       (canonical_bytes(proposal), proposal["proposal_id"]))
            return state

    def backup(self, destination: Path) -> None:
        """SQLite consistent backup to a new path; never overwrite a backup."""
        require(self.path.is_file(), "store missing", "NOT_FOUND")
        require(not destination.exists(), "backup destination exists", "CONFLICT")
        # Exclusive creation also prevents racing backup writers.
        try:
            with destination.open("xb"):
                pass
        except FileExistsError as exc:
            raise ContractError("CONFLICT", "backup destination exists") from exc
        except OSError as exc:
            raise ContractError("IO_ERROR", str(exc)) from exc
        source = target = None
        succeeded = False
        try:
            source = sqlite3.connect(self.path)
            target = sqlite3.connect(destination)
            source.backup(target)
            succeeded = True
        except sqlite3.Error as exc:
            raise ContractError("IO_ERROR", str(exc)) from exc
        finally:
            if target is not None:
                target.close()
            if source is not None:
                source.close()
            if not succeeded:
                destination.unlink(missing_ok=True)
