"""Pinned source revisions of the showcase apps (PHP, Rust and, later, Go).

The showcase repos are read-only inputs: sources are exported with
`git archive` at a commit recorded in sources.lock.json, into build/, and
built from there. Secrets stay where they live and are passed to the build by
path.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def showcases_root(environ=os.environ) -> Path:
    """Directory holding the showcase clones: $BENCH_SHOWCASES_DIR, else the directory next to this repo."""
    return Path(environ["BENCH_SHOWCASES_DIR"]) if environ.get("BENCH_SHOWCASES_DIR") else ROOT.parent


SHOWCASES = showcases_root()
LOCK_PATH = ROOT / "sources.lock.json"
BUILD_ROOT = ROOT / "build"


@dataclass(frozen=True)
class Source:
    name: str
    repo: Path
    ref: str  # moving ref; the lock file pins it to a commit
    # Regex for the first build-log line of the app's own build, after its dependencies: the build time is split
    # there. None when the source has no such split.
    app_build_marker: str | None = None


SOURCES = {
    "php-showcase": Source("php-showcase", SHOWCASES / "laravel-codicefiscale-showcase", "main"),
    # laravel-rust 0.1.4, PR #32, not yet merged.
    "rust-showcase": Source("rust-showcase", SHOWCASES / "laravel-codicefiscale-rs-showcase", "deps/laravel-rust-0.1.4",
                            app_build_marker=r"Compiling codice-fiscale-studio v"),
    # laravel-go (go.laravel.com) 0.1.1, merged to the showcase's `main` (PRs 1 and 2).
    "go-showcase": Source("go-showcase", SHOWCASES / "laravel-codicefiscale-go-showcase", "main",
                            # `go build` prints nothing, so the marker is the step's own header: the dependency
                            # part is `go mod download` and the CSS tool, the app part the (silent) `go build`.
                            app_build_marker=r"RUN CGO_ENABLED=0 go build"),
}

# Build secrets, by source: the path of a file that stays where it is.
SECRET_PATHS = {"php-showcase": SHOWCASES / "laravel-codicefiscale-showcase" / "auth.json"}


@dataclass
class Lock:
    commits: dict = field(default_factory=dict)  # source name -> full commit SHA

    def image_tag(self, variant_name: str) -> str:
        from .variants import get_variant

        v = get_variant(variant_name)
        if v.image_of:
            return self.image_tag(v.image_of)
        return f"{v.image_prefix}/{v.name}:{self.commits[v.source][:7]}"

    def sources_meta(self) -> dict:
        return {n: {"commit": c, "ref": SOURCES[n].ref if n in SOURCES else None} for n, c in self.commits.items()}

    def save(self, path: Path = LOCK_PATH) -> None:
        path.write_text(json.dumps({"commits": self.commits}, indent=1) + "\n")

    @classmethod
    def load(cls, path: Path = LOCK_PATH) -> "Lock":
        return cls(json.loads(path.read_text())["commits"])


def resolve_lock(runner) -> Lock:
    """Resolve every source's ref to a commit (git rev-parse in the showcase repo)."""
    commits = {}
    for name, src in SOURCES.items():
        res = runner(["git", "-C", str(src.repo), "rev-parse", f"{src.ref}^{{commit}}"])
        if res.returncode:
            raise RuntimeError(f"cannot resolve {src.ref} in {src.repo}: {res.stderr}")
        commits[name] = res.stdout.strip()
    return Lock(commits)


def export_argv(name: str, commit: str, dest: Path) -> list[str]:
    """Shell pipeline words to export a commit: git archive | tar -x."""
    return ["sh", "-c", f'mkdir -p "{dest}" && git -C "{SOURCES[name].repo}" archive {commit} | tar -x -C "{dest}"']
