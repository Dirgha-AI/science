"""arXiv submission bundle: the manuscript, its figures, and the runs behind it.

A finished run can leave the lab as a paper, but a paper is an argument and a
record is evidence. This module builds both at once: the directory an arXiv
submission actually is (LaTeX sources, figures, ``CITATION.cff``, a DOI-ready
metadata stub) plus the manifest that lets a reader check the paper's numbers
against the runs that produced them.

What the bundle guarantees, and how:

* every figure is hashed (sha256) and listed in ``manifest.json``;
* every cited claim is bound to the run id that produced it, and that run's
  envelope manifest digest and receipt head are recorded next to the claim, so a
  number in the text traces to an envelope that verifies offline;
* the manuscript must reference every claim (``\\claimref{id}`` or a
  ``% claim: id`` marker) and every graphic it draws must be declared, so the
  bundle cannot carry an unbound claim or an unhashed figure.

The builder refuses rather than glosses. A claim with no run id, a figure the
manuscript draws but the spec never declares, or a run that does not resolve or
verify fails the build with a named reason and nothing is written.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from . import __version__
from .envelope import verify_run
from .task import canonical_json, sha256_bytes

BUNDLE_SCHEMA = "dirgha.arxiv-bundle/v1"
SPEC_SCHEMA = "dirgha.arxiv-bundle-spec/v1"
METADATA_SCHEMA = "dirgha.arxiv-metadata/v1"

MANIFEST_NAME = "manifest.json"
EVIDENCE_TEX = "evidence.tex"
CLAIMS_STY = "dirgha-claims.sty"
CITATION_NAME = "CITATION.cff"
METADATA_NAME = "arxiv-metadata.json"
README_NAME = "README-bundle.md"

DEFAULT_LICENSE = "arXiv.org perpetual, non-exclusive license"
CFF_VERSION = "1.2.0"

# Refusal codes. Each is stable and greppable: a caller may switch on the code
# before the colon, and a reader sees the detail after it.
REFUSAL_SPEC_INVALID = "spec-invalid"
REFUSAL_MANUSCRIPT_MISSING = "manuscript-missing"
REFUSAL_OUTPUT_EXISTS = "output-exists"
REFUSAL_CLAIM_WITHOUT_RUN_ID = "claim-without-run-id"
REFUSAL_CLAIM_NOT_CITED = "claim-not-cited-in-manuscript"
REFUSAL_CLAIM_REF_UNDEFINED = "claim-ref-undefined"
REFUSAL_FIGURE_NOT_IN_MANIFEST = "figure-not-in-manifest"
REFUSAL_FIGURE_MISSING = "figure-missing"
REFUSAL_RUN_NOT_FOUND = "run-not-found"
REFUSAL_RUN_UNVERIFIED = "run-unverified"
REFUSAL_FIGURE_HASH_MISMATCH = "figure-hash-mismatch"
REFUSAL_SOURCE_HASH_MISMATCH = "source-hash-mismatch"
REFUSAL_SIDECAR_HASH_MISMATCH = "sidecar-hash-mismatch"
REFUSAL_MANIFEST_HASH_MISMATCH = "manifest-hash-mismatch"
REFUSAL_CLAIM_RUN_MISSING = "claim-run-missing"

CLAIM_REF_RE = re.compile(r"\\claimref\*?\{([^}]*)\}")
CLAIM_MARKER_RE = re.compile(r"%\s*claim:\s*([A-Za-z0-9_.:\-]+)")
GRAPHICS_RE = re.compile(r"\\includegraphics\*?\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^}]*)\}")
COMMENT_RE = re.compile(r"(?<!\\)%.*$", re.MULTILINE)

GRAPHICS_SUFFIXES = (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".ps", ".svg")


class BundleRefused(ValueError):
    """The bundle cannot be built (or verified) honestly. Carries every reason."""

    def __init__(self, refusals: Iterable[str]):
        self.refusals = list(refusals)
        super().__init__("bundle refused: " + "; ".join(self.refusals))


@dataclass(frozen=True)
class RunEvidence:
    """One run's verified provenance, as it lands in the manifest."""

    run_id: str
    task_id: str
    envelope_manifest_sha256: str
    receipt_head_hash: str
    receipt_scheme: str
    trust: str
    seal: str
    evidence: str
    run_dir: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "task_id": self.task_id,
            "envelope_manifest_sha256": self.envelope_manifest_sha256,
            "receipt_head_hash": self.receipt_head_hash,
            "receipt_scheme": self.receipt_scheme,
            "trust": self.trust,
            "seal": self.seal,
            "evidence": self.evidence,
        }

    @property
    def signed(self) -> bool:
        return self.receipt_scheme != "unsigned-dev" and self.trust != "chain-only"


@dataclass
class VerifyResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    manifest: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "manifest_sha256": self.manifest.get("body_sha256"),
            "figures": len(self.manifest.get("figures") or []),
            "claims": len(self.manifest.get("claims") or []),
            "runs": len(self.manifest.get("runs") or []),
        }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def _posix(path: str | Path) -> str:
    return Path(path).as_posix()


def _strip_comments(text: str) -> str:
    return COMMENT_RE.sub("", text)


def _norm_rel(value: Any) -> str:
    return _posix(str(value).replace("\\", "/")).lstrip("./")


def _within(root: Path, rel: str) -> Path | None:
    """Resolve ``rel`` under ``root``; ``None`` when it escapes the root."""
    if not rel or Path(rel).is_absolute():
        return None
    target = (root / rel).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target


# -- spec ------------------------------------------------------------------


def load_spec(spec_path: str | Path) -> dict[str, Any]:
    """Read a bundle spec (JSON). Raises :class:`BundleRefused` on bad input."""
    path = Path(spec_path)
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BundleRefused([f"{REFUSAL_SPEC_INVALID}: spec not found: {path}"]) from exc
    except ValueError as exc:
        raise BundleRefused([f"{REFUSAL_SPEC_INVALID}: spec is not valid JSON: {exc}"]) from exc
    if not isinstance(spec, dict):
        raise BundleRefused([f"{REFUSAL_SPEC_INVALID}: spec must be a JSON object"])
    errors = validate_spec(spec)
    if errors:
        raise BundleRefused(errors)
    return spec


def validate_spec(spec: dict[str, Any]) -> list[str]:
    """Structural errors in a bundle spec (empty list = valid)."""
    errors: list[str] = []
    schema = spec.get("schema")
    if schema is not None and schema != SPEC_SCHEMA:
        errors.append(f"{REFUSAL_SPEC_INVALID}: unknown spec schema {schema!r}")
    title = spec.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append(f"{REFUSAL_SPEC_INVALID}: title is required")

    paper = spec.get("paper")
    if not isinstance(paper, dict):
        errors.append(f"{REFUSAL_SPEC_INVALID}: paper is required")
        paper = {}
    if not isinstance(paper.get("main"), str) or not paper["main"].strip():
        errors.append(f"{REFUSAL_SPEC_INVALID}: paper.main is required (the LaTeX entry point)")
    elif not _norm_rel(paper["main"]).endswith(".tex"):
        errors.append(f"{REFUSAL_SPEC_INVALID}: paper.main must be a .tex file")

    figures = spec.get("figures", [])
    if not isinstance(figures, list):
        errors.append(f"{REFUSAL_SPEC_INVALID}: figures must be a list")
        figures = []
    for i, figure in enumerate(figures):
        if not isinstance(figure, dict) or not isinstance(figure.get("path"), str) or not figure["path"].strip():
            errors.append(f"{REFUSAL_SPEC_INVALID}: figures[{i}].path is required")
            continue
        if _norm_rel(figure["path"]) == _norm_rel(paper.get("main", "")):
            errors.append(f"{REFUSAL_SPEC_INVALID}: figures[{i}] is the manuscript source")

    claims = spec.get("claims", [])
    if not isinstance(claims, list):
        errors.append(f"{REFUSAL_SPEC_INVALID}: claims must be a list")
        claims = []
    seen: set[str] = set()
    for i, claim in enumerate(claims):
        if not isinstance(claim, dict):
            errors.append(f"{REFUSAL_SPEC_INVALID}: claims[{i}] must be an object")
            continue
        claim_id = claim.get("claim_id")
        if not isinstance(claim_id, str) or not claim_id.strip():
            errors.append(f"{REFUSAL_SPEC_INVALID}: claims[{i}].claim_id is required")
            continue
        if claim_id in seen:
            errors.append(f"{REFUSAL_SPEC_INVALID}: duplicate claim_id {claim_id!r}")
        seen.add(claim_id)
    return errors


# -- manuscript scan -------------------------------------------------------


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def source_closure(root: Path, main: str) -> list[str]:
    """Every ``.tex`` file reachable from ``main`` through \\input/\\include."""
    root = Path(root)
    seen: set[str] = set()
    order: list[str] = []
    queue = [_norm_rel(main)]
    while queue:
        rel = queue.pop(0)
        if rel in seen:
            continue
        target = _within(root, rel)
        if target is None or not target.is_file():
            continue
        seen.add(rel)
        order.append(rel)
        if not rel.endswith(".tex"):
            continue
        body = _strip_comments(_read_text(target))
        for raw in INPUT_RE.findall(body):
            child = _norm_rel(raw)
            if not child:
                continue
            candidates = [child] if child.endswith(".tex") else [child, child + ".tex"]
            for candidate in candidates:
                probe = _within(root, candidate)
                if probe is not None and probe.is_file():
                    queue.append(candidate)
                    break
            else:
                queue.append(candidates[-1])
    return order


def claim_refs(root: Path, sources: Iterable[str]) -> dict[str, list[str]]:
    """Claim ids the manuscript cites, mapped to the files that cite them."""
    refs: dict[str, list[str]] = {}
    for rel in sources:
        target = _within(Path(root), rel)
        if target is None or not target.is_file():
            continue
        text = _read_text(target)
        active = _strip_comments(text)
        found = CLAIM_REF_RE.findall(active)
        found += CLAIM_MARKER_RE.findall(text)
        for raw in found:
            claim_id = raw.strip()
            if claim_id:
                refs.setdefault(claim_id, []).append(rel)
    return refs


def graphics_refs(root: Path, sources: Iterable[str]) -> list[str]:
    """Every path the manuscript draws with \\includegraphics, in order."""
    out: list[str] = []
    for rel in sources:
        target = _within(Path(root), rel)
        if target is None or not target.is_file():
            continue
        for raw in GRAPHICS_RE.findall(_strip_comments(_read_text(target))):
            path = _norm_rel(raw.strip())
            if path and path not in out:
                out.append(path)
    return out


def _graphics_match(ref: str, declared: Iterable[str]) -> str | None:
    """Resolve a drawn path (possibly extensionless) to a declared figure."""
    declared = list(declared)
    if ref in declared:
        return ref
    if not Path(ref).suffix:
        for suffix in GRAPHICS_SUFFIXES:
            if ref + suffix in declared:
                return ref + suffix
    return None


# -- runs ------------------------------------------------------------------


def index_runs(runs_root: str | Path | None) -> dict[str, Path]:
    """Map run id -> envelope dir for every ``manifest.json`` under ``runs_root``."""
    if runs_root is None:
        return {}
    root = Path(runs_root)
    if not root.is_dir():
        return {}
    index: dict[str, Path] = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        if MANIFEST_NAME in filenames and "receipt.json" in filenames:
            index.setdefault(Path(dirpath).name, Path(dirpath))
    return index


def collect_run_evidence(
    run_ids: Iterable[str],
    index: dict[str, Path],
    *,
    claimed_by: dict[str, list[str]] | None = None,
) -> tuple[dict[str, RunEvidence], list[str]]:
    """Verify each run envelope offline; return evidence plus refusals."""
    claimed_by = claimed_by or {}
    evidence: dict[str, RunEvidence] = {}
    refusals: list[str] = []
    for run_id in run_ids:
        who = ", ".join(claimed_by.get(run_id, ())) or "the bundle"
        run_dir = index.get(run_id)
        if run_dir is None:
            refusals.append(f"{REFUSAL_RUN_NOT_FOUND}: {run_id} (cited by {who})")
            continue
        report = verify_run(run_dir)
        if not report.ok:
            detail = report.errors[0] if report.errors else "envelope did not verify"
            refusals.append(f"{REFUSAL_RUN_UNVERIFIED}: {run_id} ({who}): {detail}")
            continue
        try:
            envelope = json.loads((run_dir / MANIFEST_NAME).read_text(encoding="utf-8"))
            receipt = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            refusals.append(f"{REFUSAL_RUN_UNVERIFIED}: {run_id} ({who}): {exc}")
            continue
        evidence[run_id] = RunEvidence(
            run_id=run_id,
            task_id=str(envelope.get("task_id", "")),
            envelope_manifest_sha256=str(receipt.get("manifest_sha256", "")),
            receipt_head_hash=str(receipt.get("head_hash", "")),
            receipt_scheme=str(receipt.get("scheme", "")),
            trust=report.trust,
            seal=report.seal,
            evidence=report.evidence,
            run_dir=_posix(run_dir),
        )
    return evidence, refusals


# -- generated files -------------------------------------------------------


def _tex_escape(value: str) -> str:
    out = str(value)
    for raw, escaped in (
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ):
        out = out.replace(raw, escaped)
    return out


def evidence_table(claims: list[dict[str, Any]], runs: dict[str, RunEvidence]) -> str:
    """LaTeX table: claim -> run id -> envelope digest, for \\input{evidence}."""
    lines = [
        "% Generated by dirgha-science bundle. Do not edit: it is hashed into",
        "% manifest.json, and a hand edit fails `dirgha-science bundle verify`.",
        r"\begin{center}\small",
        r"\begin{tabular}{@{}llll@{}}",
        r"\hline",
        r"Claim & Run & Envelope manifest sha256 & Receipt head \\",
        r"\hline",
    ]
    for claim in claims:
        run = runs.get(claim["run_id"])
        digest = (run.envelope_manifest_sha256[:16] + "\\ldots") if run else "not recorded"
        head = (run.receipt_head_hash[:12] + "\\ldots") if run else "not recorded"
        lines.append(
            f"{_tex_escape(claim['claim_id'])} & \\texttt{{{_tex_escape(claim['run_id'])}}} & "
            f"\\texttt{{{digest}}} & \\texttt{{{head}}} \\\\"
        )
    lines += [r"\hline", r"\end{tabular}", r"\end{center}", ""]
    return "\n".join(lines)


CLAIMS_STY_BODY = r"""% dirgha-science bundle: marker macros used by an evidence-backed manuscript.
% \claimref{id} marks the sentence whose number is backed by run id <id>;
% `dirgha-science bundle verify` refuses a claim the manuscript never marks.
% No package dependencies beyond LaTeX2e itself, so it compiles anywhere.
\NeedsTeXFormat{LaTeX2e}
\ProvidesPackage{dirgha-claims}[2026/12/23 v1 claim markers]
\newcommand{\claimref}[1]{\textsuperscript{[{\scriptsize\textsf{#1}}]}}
\endinput
"""


def _yaml_str(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def _author_keys(author: Any) -> tuple[str, str]:
    if isinstance(author, str):
        parts = author.split()
        if len(parts) == 1:
            return "", parts[0]
        return " ".join(parts[:-1]), parts[-1]
    if isinstance(author, dict):
        if author.get("given_names") or author.get("family_names"):
            return str(author.get("given_names", "")), str(author.get("family_names", ""))
        name = str(author.get("name", ""))
        parts = name.split()
        if len(parts) <= 1:
            return "", name
        return " ".join(parts[:-1]), parts[-1]
    return "", ""


def citation_cff(spec: dict[str, Any], *, version: str, date: str) -> str:
    """A CFF 1.2.0 record for the manuscript (YAML, written by hand, no dep)."""
    lines = [
        "cff-version: 1.2.0",
        f"message: {_yaml_str('To reference this work, cite it as below.')}",
        "type: generic",
        f"title: {_yaml_str(spec['title'])}",
    ]
    authors = spec.get("authors") or []
    if authors:
        lines.append("authors:")
        for author in authors:
            given, family = _author_keys(author)
            if family:
                lines.append(f"  - family-names: {_yaml_str(family)}")
            if given:
                lines.append(f"    given-names: {_yaml_str(given)}")
            if isinstance(author, dict) and author.get("affiliation"):
                lines.append(f"    affiliation: {_yaml_str(str(author['affiliation']))}")
            if isinstance(author, dict) and author.get("orcid"):
                lines.append(f"    orcid: {_yaml_str(str(author['orcid']))}")
    lines += [
        f"version: {_yaml_str(version)}",
        f"date-released: {date}",
    ]
    abstract = spec.get("abstract")
    if isinstance(abstract, str) and abstract.strip():
        lines.append(f"abstract: {_yaml_str(abstract.strip())}")
    arxiv = spec.get("arxiv") or {}
    if arxiv.get("license"):
        lines.append(f"license: {_yaml_str(str(arxiv['license']))}")
    return "\n".join(lines) + "\n"


def metadata_stub(spec: dict[str, Any], *, created_at: str, manifest_path: str) -> str:
    """The DOI-ready arXiv metadata stub. Honest about being a stub."""
    arxiv = spec.get("arxiv") or {}
    payload = {
        "schema": METADATA_SCHEMA,
        "status": "stub",
        "doi": None,
        "title": spec["title"],
        "authors": spec.get("authors") or [],
        "abstract": (spec.get("abstract") or "").strip(),
        "primary_category": arxiv.get("primary_category"),
        "categories": arxiv.get("categories") or ([arxiv["primary_category"]] if arxiv.get("primary_category") else []),
        "license": arxiv.get("license") or DEFAULT_LICENSE,
        "comments": arxiv.get("comments"),
        "created_at": created_at,
        "evidence_manifest": manifest_path,
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def readme_text(spec: dict[str, Any], manifest: dict[str, Any]) -> str:
    verification = manifest.get("verification") or {}
    figures = manifest.get("figures") or []
    unsigned = verification.get("runs_unsigned") or []
    lines = [
        f"# {spec['title']} — submission bundle",
        "",
        "Built by `dirgha-science bundle`. The manuscript, its figures and the runs",
        "behind its numbers travel together: `manifest.json` hashes every figure and",
        "binds every cited claim to the run id whose envelope produced it.",
        "",
        "## Contents",
        "",
        f"- `{manifest['paper']['main']}` — manuscript entry point (compile with pdflatex)",
        f"- `{EVIDENCE_TEX}` — claim → run → envelope digest table (`\\input{{evidence}}`)",
        f"- `{CITATION_NAME}`, `{METADATA_NAME}` — citation and arXiv metadata (stub)",
        f"- `{MANIFEST_NAME}` — the evidence manifest",
        "",
        "## Verify",
        "",
        "```",
        "dirgha-science bundle verify <this dir>",
        "```",
        "",
        f"- figures hashed: {verification.get('figures_hashed', len(figures))}",
        f"- claims bound to a run: {verification.get('claims_bound', 0)}",
        f"- runs verified offline: {verification.get('runs_verified', 0)}",
    ]
    if unsigned:
        lines.append(
            "- runs whose envelope is unsigned (`unsigned-dev`): "
            + ", ".join(f"`{run_id}`" for run_id in unsigned)
            + " — their chains verify but carry no signature, so treat them as integrity-checked, not authenticated."
        )
    lines.append("")
    return "\n".join(lines) + "\n"


# -- build -----------------------------------------------------------------


def _copy_manuscript(src_root: Path, dst_root: Path, *, exclude: Iterable[Path] = ()) -> list[str]:
    """Copy the manuscript tree verbatim; figures keep the paths LaTeX expects."""
    excluded = {Path(item).resolve() for item in exclude}
    copied: list[str] = []
    for path in sorted(src_root.rglob("*")):
        if not path.is_file():
            continue
        if ".git" in path.parts or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        resolved = path.resolve()
        if any(resolved == ex or ex in resolved.parents for ex in excluded):
            continue
        rel = _posix(path.relative_to(src_root))
        target = dst_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied.append(rel)
    return copied


def build_bundle(
    spec_path: str | Path,
    out_dir: str | Path,
    *,
    runs_root: str | Path | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Assemble an arXiv submission bundle, or refuse with named reasons.

    The spec sits in the manuscript directory: ``paper.main`` and every figure
    path are relative to the spec's own directory. Nothing lands in ``out_dir``
    unless the whole bundle holds together — the build stages in a temp tree and
    only promotes it on success.
    """
    spec = load_spec(spec_path)
    spec_dir = Path(spec_path).resolve().parent
    out = Path(out_dir).resolve()
    if out.exists() and not overwrite:
        raise BundleRefused([f"{REFUSAL_OUTPUT_EXISTS}: {out} exists (pass --overwrite to replace it)"])
    if out.exists() and not out.is_dir():
        raise BundleRefused([f"{REFUSAL_OUTPUT_EXISTS}: {out} is a file, not a bundle directory"])
    out.parent.mkdir(parents=True, exist_ok=True)

    staging = Path(tempfile.mkdtemp(prefix=".bundle-build-", dir=out.parent))
    try:
        manifest = _build_into(spec, Path(spec_path).resolve(), spec_dir, staging, runs_root=runs_root)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if out.exists():
        shutil.rmtree(out)
    staging.rename(out)
    return manifest


def _build_into(
    spec: dict[str, Any],
    spec_path: Path,
    spec_dir: Path,
    staging: Path,
    *,
    runs_root: str | Path | None,
) -> dict[str, Any]:
    refusals: list[str] = []
    paper = spec["paper"]
    main = _norm_rel(paper["main"])

    if runs_root is None and isinstance(spec.get("runs_root"), str):
        runs_root = (spec_dir / spec["runs_root"]).resolve()
    runs_dir = Path(runs_root).resolve() if runs_root is not None else None

    manuscript_root = spec_dir
    if isinstance(spec.get("manuscript_root"), str) and spec["manuscript_root"].strip():
        candidate = _within(spec_dir, _norm_rel(spec["manuscript_root"]))
        if candidate is None or not candidate.is_dir():
            refusals.append(
                f"{REFUSAL_SPEC_INVALID}: manuscript_root {spec['manuscript_root']!r} is not a directory"
            )
            raise BundleRefused(refusals)
        manuscript_root = candidate

    main_src = _within(manuscript_root, main)
    if main_src is None or not main_src.is_file():
        refusals.append(f"{REFUSAL_MANUSCRIPT_MISSING}: {main} (paper.main, relative to the manuscript root)")
        raise BundleRefused(refusals)

    exclude = [spec_path] + ([runs_dir] if runs_dir is not None else [])
    copied = _copy_manuscript(manuscript_root, staging, exclude=exclude)

    scanned = source_closure(staging, main)
    if main not in scanned:
        refusals.append(f"{REFUSAL_MANUSCRIPT_MISSING}: {main} did not survive the copy")
        raise BundleRefused(refusals)

    declared_figures = [_norm_rel(f["path"]) for f in spec.get("figures", [])]
    figures: list[dict[str, Any]] = []
    for raw in spec.get("figures", []):
        rel = _norm_rel(raw["path"])
        target = _within(staging, rel)
        if target is None:
            refusals.append(f"{REFUSAL_SPEC_INVALID}: figure {rel} escapes the manuscript root")
            continue
        if not target.is_file():
            refusals.append(f"{REFUSAL_FIGURE_MISSING}: {rel}")
            continue
        figures.append(
            {
                "path": rel,
                "sha256": _sha256_file(target),
                "bytes": target.stat().st_size,
                "caption": str(raw.get("caption") or ""),
                "run_ids": [
                    str(item)
                    for item in (raw.get("run_ids") or ([raw["run_id"]] if raw.get("run_id") else []))
                ],
            }
        )

    for drawn in graphics_refs(staging, scanned):
        if _graphics_match(drawn, declared_figures) is None:
            refusals.append(
                f"{REFUSAL_FIGURE_NOT_IN_MANIFEST}: {drawn} (drawn by the manuscript, absent from figures[])"
            )

    claims = spec.get("claims", [])
    claim_ids = [claim["claim_id"] for claim in claims]
    for claim in claims:
        named = claim.get("figure")
        if named and _norm_rel(named) not in declared_figures:
            refusals.append(
                f"{REFUSAL_FIGURE_NOT_IN_MANIFEST}: {_norm_rel(named)} "
                f"(cited by claim {claim['claim_id']}, absent from figures[])"
            )
    cited = claim_refs(staging, scanned)
    for claim_id in claim_ids:
        if claim_id not in cited:
            refusals.append(
                f"{REFUSAL_CLAIM_NOT_CITED}: {claim_id} (declared in the spec, never marked in the manuscript)"
            )
    for claim_id, where in sorted(cited.items()):
        if claim_id not in claim_ids:
            refusals.append(f"{REFUSAL_CLAIM_REF_UNDEFINED}: {claim_id} cited in {where[0]}")

    claimed_by: dict[str, list[str]] = {}
    for claim in claims:
        run_id = claim.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            refusals.append(
                f"{REFUSAL_CLAIM_WITHOUT_RUN_ID}: {claim['claim_id']} (no run id, so the number is untraceable)"
            )
            continue
        claimed_by.setdefault(run_id.strip(), []).append(claim["claim_id"])
    for figure in figures:
        for run_id in figure["run_ids"]:
            claimed_by.setdefault(run_id, []).append(f"figure {figure['path']}")

    index = index_runs(runs_dir if runs_dir is not None else spec_dir)
    run_evidence, run_refusals = collect_run_evidence(claimed_by.keys(), index, claimed_by=claimed_by)
    refusals.extend(run_refusals)

    if refusals:
        raise BundleRefused(refusals)

    bound_claims: list[dict[str, Any]] = []
    for claim in claims:
        run_id = claim["run_id"].strip()
        run = run_evidence[run_id]
        bound_claims.append(
            {
                "claim_id": claim["claim_id"],
                "text": str(claim.get("text") or ""),
                "run_id": run_id,
                "figure": _norm_rel(claim["figure"]) if claim.get("figure") else None,
                "locator": str(claim.get("locator") or ""),
                "run_task_id": run.task_id,
                "run_manifest_sha256": run.envelope_manifest_sha256,
                "run_receipt_head_hash": run.receipt_head_hash,
                "run_receipt_scheme": run.receipt_scheme,
            }
        )

    (staging / EVIDENCE_TEX).write_text(evidence_table(bound_claims, run_evidence), encoding="utf-8")
    (staging / CLAIMS_STY).write_text(CLAIMS_STY_BODY, encoding="utf-8")
    figure_paths = {figure["path"] for figure in figures}
    sources = sorted({path for path in copied if path not in figure_paths} | {EVIDENCE_TEX, CLAIMS_STY})

    verification = {
        "figures_hashed": len(figures),
        "claims_bound": len(bound_claims),
        "runs_verified": len(run_evidence),
        "runs_unsigned": sorted(ev.run_id for ev in run_evidence.values() if not ev.signed),
        "run_verification": (
            "offline envelope re-hash (manifest digest, event chain, receipt head); "
            "signatures are not checked without a key"
        ),
    }

    manifest: dict[str, Any] = {
        "schema": BUNDLE_SCHEMA,
        "created_at": _now(),
        "tool": {"name": "dirgha-science", "version": __version__},
        "paper": {"title": spec["title"], "main": main, "sources": [], "sources_sha256": ""},
        "figures": sorted(figures, key=lambda item: item["path"]),
        "runs": [run_evidence[run_id].to_dict() for run_id in sorted(run_evidence)],
        "claims": bound_claims,
        "sidecars": [],
        "evidence_table": EVIDENCE_TEX,
        "verification": verification,
    }

    created_at = manifest["created_at"]
    (staging / CITATION_NAME).write_text(
        citation_cff(spec, version=str(spec.get("version") or "1.0.0"), date=created_at[:10]),
        encoding="utf-8",
    )
    (staging / METADATA_NAME).write_text(
        metadata_stub(spec, created_at=created_at, manifest_path=MANIFEST_NAME), encoding="utf-8"
    )
    (staging / README_NAME).write_text(readme_text(spec, manifest), encoding="utf-8")

    manifest["paper"]["sources"] = [
        {
            "path": rel,
            "sha256": _sha256_file(staging / rel),
            "bytes": (staging / rel).stat().st_size,
            "generated": rel in (EVIDENCE_TEX, CLAIMS_STY),
        }
        for rel in sources
    ]
    manifest["paper"]["sources_sha256"] = sha256_bytes(
        canonical_json([[item["path"], item["sha256"]] for item in manifest["paper"]["sources"]])
    )
    manifest["sidecars"] = [
        {
            "path": name,
            "sha256": _sha256_file(staging / name),
            "bytes": (staging / name).stat().st_size,
        }
        for name in (CITATION_NAME, METADATA_NAME, README_NAME)
    ]

    body = {key: value for key, value in manifest.items() if key != "body_sha256"}
    manifest["body_sha256"] = sha256_bytes(canonical_json(body))
    (staging / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


# -- verify ----------------------------------------------------------------


def verify_bundle(bundle_dir: str | Path, *, runs_root: str | Path | None = None) -> VerifyResult:
    """Re-check a built bundle from the files on disk.

    Recomputes the manifest body hash, every figure and source digest, and every
    claim-to-run binding; with ``runs_root`` it also re-verifies the envelopes,
    so a bundle whose figure was swapped after hashing (or whose run was edited
    afterwards) fails rather than passing on the strength of its own manifest.
    """
    root = Path(bundle_dir)
    manifest_path = root / MANIFEST_NAME
    if not manifest_path.is_file():
        return VerifyResult(False, [f"{REFUSAL_MANIFEST_HASH_MISMATCH}: {MANIFEST_NAME} is missing"])
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return VerifyResult(False, [f"{REFUSAL_MANIFEST_HASH_MISMATCH}: {MANIFEST_NAME} unreadable: {exc}"])

    errors: list[str] = []
    if manifest.get("schema") != BUNDLE_SCHEMA:
        errors.append(f"{REFUSAL_SPEC_INVALID}: unknown bundle schema {manifest.get('schema')!r}")

    body = {key: value for key, value in manifest.items() if key != "body_sha256"}
    if sha256_bytes(canonical_json(body)) != manifest.get("body_sha256"):
        errors.append(f"{REFUSAL_MANIFEST_HASH_MISMATCH}: body_sha256 does not match manifest.json")

    paper = manifest.get("paper") or {}
    for source in paper.get("sources") or []:
        target = _within(root, str(source.get("path", "")))
        if target is None or not target.is_file():
            errors.append(f"{REFUSAL_SOURCE_HASH_MISMATCH}: {source.get('path')} is missing")
        elif _sha256_file(target) != source.get("sha256"):
            errors.append(f"{REFUSAL_SOURCE_HASH_MISMATCH}: {source['path']}")

    for figure in manifest.get("figures") or []:
        target = _within(root, str(figure.get("path", "")))
        if target is None or not target.is_file():
            errors.append(f"{REFUSAL_FIGURE_MISSING}: {figure.get('path')}")
        elif _sha256_file(target) != figure.get("sha256"):
            errors.append(f"{REFUSAL_FIGURE_HASH_MISMATCH}: {figure['path']}")

    for sidecar in manifest.get("sidecars") or []:
        target = _within(root, str(sidecar.get("path", "")))
        if target is None or not target.is_file():
            errors.append(f"{REFUSAL_SIDECAR_HASH_MISMATCH}: {sidecar.get('path')} is missing")
        elif _sha256_file(target) != sidecar.get("sha256"):
            errors.append(f"{REFUSAL_SIDECAR_HASH_MISMATCH}: {sidecar['path']}")

    runs = {run.get("run_id"): run for run in manifest.get("runs") or []}
    for claim in manifest.get("claims") or []:
        claim_id = claim.get("claim_id")
        run_id = claim.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            errors.append(f"{REFUSAL_CLAIM_WITHOUT_RUN_ID}: {claim_id}")
            continue
        run = runs.get(run_id)
        if run is None:
            errors.append(f"{REFUSAL_CLAIM_RUN_MISSING}: {claim_id} cites {run_id}, absent from runs[]")
            continue
        if not run.get("envelope_manifest_sha256") or not run.get("receipt_head_hash"):
            errors.append(f"{REFUSAL_CLAIM_RUN_MISSING}: {run_id} carries no receipt digest")
        if claim.get("run_manifest_sha256") != run.get("envelope_manifest_sha256"):
            errors.append(f"{REFUSAL_CLAIM_RUN_MISSING}: {claim_id} digest does not match run {run_id}")

    tex_sources = [str(item.get("path")) for item in paper.get("sources") or [] if str(item.get("path")).endswith(".tex")]
    cited = claim_refs(root, tex_sources)
    for claim in manifest.get("claims") or []:
        if claim.get("claim_id") not in cited:
            errors.append(f"{REFUSAL_CLAIM_NOT_CITED}: {claim.get('claim_id')}")

    if runs_root is not None:
        evidence, refusals = collect_run_evidence(runs.keys(), index_runs(runs_root))
        errors.extend(refusals)
        for run_id, seen in evidence.items():
            if seen.envelope_manifest_sha256 != runs[run_id].get("envelope_manifest_sha256"):
                errors.append(
                    f"{REFUSAL_RUN_UNVERIFIED}: {run_id}: envelope digest changed since the bundle was built"
                )

    return VerifyResult(ok=not errors, errors=errors, manifest=manifest)
