"""Approval and telemetry for the optional desktop Work IQ session."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from threading import Lock
from time import perf_counter

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from . import workiq
from .copilot import Copilot, unique_keys
from .planner import ProviderError, StructuredAdapter

TRUST = Path("C:/Program Files/PMO-Demo/authority.pub") if os.name == "nt" else Path("/etc/pmo-demo/authority.pub")


def approval(objective):
    """The independently installed admin key is never selected by a browser or manifest."""
    try:
        tenant, client, user = workiq.settings()
        path = Path(os.environ["PMO_APPROVAL"])
        raw = path.read_bytes()
        Ed25519PublicKey.from_public_bytes(TRUST.read_bytes()).verify(Path(str(path)+".sig").read_bytes(), raw)
        permit = json.loads(raw, object_pairs_hook=unique_keys)
        expected = dict(tenant=tenant, client=client, user=user, scope=workiq.SCOPE,
                        data="isolated-synthetic-only", enabled=True, consent=True,
                        billing=True, capacity=True, isolated=True)
        if any(permit[k] != v or type(permit[k]) is not type(v) for k,v in expected.items()):
            raise ValueError
        if datetime.fromisoformat(permit["expires"]) <= datetime.now(timezone.utc):
            raise ValueError
        if not isinstance(permit["objectives"], list) or objective not in permit["objectives"]:
            raise ValueError
        return tenant, client, user
    except Exception:
        raise ProviderError("Blocked. Verify signed approval, test identity, scope and allowed objective.") from None


def limit(name, default, maximum):
    try:
        return min(maximum, max(1, int(os.getenv("PMO_"+name, default))))
    except ValueError:
        return default


class Session:
    def __init__(self):
        self.client = self.identity = None
        self.lock = Lock()
        self.left = limit("INFERENCES", 20, 100)
        self.stats = dict(last_success=None, last_error=None, task=None, latency_ms=None,
                          validation="Not attempted")

    def diagnostics(self):
        status = "Unavailable · approval required"
        if os.getenv("PMO_APPROVAL"):
            try:
                workiq.settings()
                status = "Configured · unverified"
            except ProviderError:
                status = "Unavailable · incomplete configuration"
        if self.stats["last_error"]:
            status = "Unavailable · last attempt failed"
        elif self.stats["last_success"]:
            status = "Verified · last inference succeeded"
        return dict(**self.stats, status=status, remaining=self.left,
                    mechanism="Microsoft 365 Copilot · Work IQ REST · delegated Entra")

    def run(self, objective, callback):
        if not self.lock.acquire(False):
            raise ProviderError("Another inference is in progress")
        started = perf_counter()
        self.stats.update(task="authorisation", validation="Not attempted")
        try:
            identity = approval(objective)
            if not self.left:
                raise ProviderError("Inference budget exhausted")
            if self.identity != identity:
                self.client = workiq.sign_in()
                self.identity = identity
            with closing(sqlite3.connect(":memory:")) as db:
                model = Live(self, objective, db)
                result = callback(model)
                if not model.attempted:
                    raise ProviderError('Clarify scope and select an explicit reporting period before inference.')
            self.stats.update(last_success=datetime.now(timezone.utc).isoformat(),
                              last_error=None, validation="Accepted")
            return result
        except Exception as exc:
            self.identity = self.client = None
            reason = str(exc) if isinstance(exc, ProviderError) else "Provider or validation failed"
            self.stats.update(last_error=reason, validation="Stopped")
            raise ProviderError(reason) from None
        finally:
            self.stats["latency_ms"] = round((perf_counter()-started)*1000)
            self.lock.release()


class Live(StructuredAdapter):
    """Reuse the pilot's strict parser, duplicate-key rejection and inference budget."""
    def __init__(self, session, objective, db):
        self.session, self.objective = session, objective
        self.attempted = False
        self.adapter = Copilot(self, db)

    def ask(self, prompt):
        if len(prompt) > 24000 or self.session.left <= 0:
            raise ProviderError("Context or inference limit reached")
        if approval(self.objective) != self.session.identity:
            raise ProviderError("Approval changed")
        self.attempted = True
        self.session.left -= 1
        raw = self.session.client.ask(prompt)
        if len(raw.encode()) > limit("RESPONSE_BYTES", 4096, 4096):
            raise ProviderError("Response too large")
        return raw

    def propose(self, observation):
        from .interpretation import Proposal
        view = json.loads(observation)
        self.session.stats.update(task=view["stage"], validation="Pending")
        policy = ("Interpret the objective. Select exactly one permitted tool for this stage. "
                  "Copy project, period, report, revision. Choose clarify for ambiguity. "
                  "First retrieve relevant categories or inspect a topic, gaps, message or snapshot. "
                  "Then select only supported references, exact message quotes or sentence indexes. "
                  "Choose draft only for an existing routed request. No approvals or delivery.")
        return self.adapter.ask(view["stage"], policy, view, Proposal,
                                lambda p: p.tool in view["allowed"]).model_dump_json()
