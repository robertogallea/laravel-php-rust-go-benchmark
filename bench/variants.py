"""The variants under test, declared as data.

Each variant says which source it builds from (see sources.py), how to build
it, which environment it runs with and where it listens. Adding a variant is
adding an entry here: the figures take their order (figdata.PRESENTATION_ORDER; the run plan keeps the order of VARIANTS) and
labels from it.
"""

from dataclasses import dataclass, field

# A fixed throwaway key: the benchmark never touches real data. Every app takes
# the `base64:` form.
BENCH_APP_KEY = "base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="


@dataclass(frozen=True)
class Variant:
    name: str
    source: str  # key into sources.SOURCES
    port: int  # container port
    image_prefix: str = "bench"
    health_path: str = "/up"
    build_secrets: dict = field(default_factory=dict)  # secret id -> key into sources.SECRET_PATHS
    env: dict = field(default_factory=dict)
    docker_args: tuple = ()  # extra `docker run` words the image needs outside the app
    dockerfile: str | None = None  # path relative to the repo root, when the variant is a build overlay
    build_contexts: dict = field(default_factory=dict)  # named BuildKit contexts: name -> path relative to the repo root
    profile_env: dict = field(default_factory=dict)  # CPU profile -> extra env (e.g. worker counts)
    base_variant: str | None = None  # built on top of this variant's image (an overlay, see overlays/)
    overlay: str | None = None  # directory under overlays/ holding the Dockerfile
    label: str | None = None  # name in figures and tables; defaults to the variant name
    image_of: str | None = None  # runs another variant's image (no build of its own), e.g. the same image with other env


_PHP_DEPLOYED_ENV = {
    "APP_ENV": "production",
    "APP_DEBUG": "false",
    "APP_KEY": BENCH_APP_KEY,
    "DB_CONNECTION": "sqlite",
    "DB_DATABASE": "/app/database/database.sqlite",
    "SESSION_DRIVER": "database",
    "CACHE_STORE": "database",
    "QUEUE_CONNECTION": "sync",
    "LOG_CHANNEL": "stderr",
    "PORT": "10000",
}


VARIANTS = {
    "rust": Variant(
        name="rust",
        label="Rust",
        source="rust-showcase",
        port=10000,
        env={
            "APP_ENV": "production",
            "APP_DEBUG": "false",
            "APP_KEY": BENCH_APP_KEY,
            "APP_URL": "http://localhost",
            "SERVER_HOST": "0.0.0.0",
            "PORT": "10000",
        },
    ),
    # Mirrors render.yaml of the PHP showcase.
    "php-fpm-deployed": Variant(
        name="php-fpm-deployed",
        label="PHP-FPM (as deployed)",
        source="php-showcase",
        port=10000,
        build_secrets={"composer_auth": "php-showcase"},
        # The showcase's `FROM php:8.4-fpm-alpine` follows the moving tag (the local copy was 8.4.24, Octane's base
        # is 8.4.28). A named context replaces that image without touching the showcase's Dockerfile.
        build_contexts={"php:8.4-fpm-alpine": "docker-image://php:8.4.28-fpm-alpine"},
        # The image's start script makes dirs under /tmp/nginx, which the build left root-owned,
        # while the image runs as www-data (uid 82): a tmpfs owned by www-data lets it start.
        docker_args=("--tmpfs", "/tmp/nginx:uid=82,gid=82,mode=755"),
        env=_PHP_DEPLOYED_ENV,
    ),
    # Same image contents as php-fpm-deployed plus configuration only: see overlays/php-fpm-tuned/
    # and docs/variants.md for every setting.
    "php-fpm-tuned": Variant(
        name="php-fpm-tuned",
        label="PHP-FPM (tuned)",
        source="php-showcase",
        port=10000,
        base_variant="php-fpm-deployed",
        overlay="php-fpm-tuned",
        docker_args=("--tmpfs", "/tmp/nginx:uid=82,gid=82,mode=755"),
        env={**_PHP_DEPLOYED_ENV, "SESSION_DRIVER": "file", "CACHE_STORE": "file"},
        profile_env={
            "free": {"PHP_FPM_PM": "static", "PHP_FPM_MAX_CHILDREN": "1"},
            "cpu1": {"PHP_FPM_PM": "static", "PHP_FPM_MAX_CHILDREN": "4"},
        },
    ),
    # Laravel Octane on FrankenPHP: same PHP 8.4 and revision, Octane added by overlays/php-octane.
    "php-octane-frankenphp": Variant(
        name="php-octane-frankenphp",
        label="Octane (FrankenPHP)",
        source="php-showcase",
        port=10000,
        build_secrets={"composer_auth": "php-showcase"},
        dockerfile="overlays/php-octane/Dockerfile",
        build_contexts={"overlay": "overlays/php-octane"},
        env={
            "APP_ENV": "production",
            "APP_DEBUG": "false",
            "APP_KEY": BENCH_APP_KEY,
            "DB_CONNECTION": "sqlite",
            "DB_DATABASE": "/app/database/database.sqlite",
            "SESSION_DRIVER": "file",
            "CACHE_STORE": "file",
            "QUEUE_CONNECTION": "sync",
            "LOG_CHANNEL": "stderr",
            "OCTANE_SERVER": "frankenphp",
            "PORT": "10000",
        },
        # One worker per CPU of quota. Measured on the home page, /people and decode (c=10): more workers
        # than CPUs bought no throughput and cost memory and tail latency (see overlays/php-octane/README.md).
        profile_env={"free": {"OCTANE_WORKERS": "1"}, "cpu1": {"OCTANE_WORKERS": "1"}},
    ),
    # The Go showcase on laravel-go. Same conventions as Rust: PORT, SERVER_HOST, Host: localhost; the image
    # makes its own APP_KEY when none is given, the harness passes the throwaway one like for the others.
    "go": Variant(
        name="go",
        label="Go",
        source="go-showcase",
        port=10000,
        env={
            "APP_ENV": "production",
            "APP_DEBUG": "false",
            "APP_KEY": BENCH_APP_KEY,
            "APP_URL": "http://localhost",
            "SERVER_HOST": "0.0.0.0",
            "PORT": "10000",
        },
    ),
}

# Diagnostic variants: runnable by name (`bench run --variants go-gomaxprocs1`) but not part of VARIANTS, so the
# default matrix, the quick groups and the figures never include them.
DIAGNOSTIC_VARIANTS = {
    # The pinned Go image with the Go scheduler limited to one P. Explains Go's tail latency under `--cpus=1`
    # (see docs/go-gomaxprocs1.md). Not a tuning proposal: a diagnostic.
    "go-gomaxprocs1": Variant(
        name="go-gomaxprocs1",
        label="Go (diagnostic, GOMAXPROCS=1)",
        source="go-showcase",
        port=10000,
        image_of="go",
        env={**VARIANTS["go"].env, "GOMAXPROCS": "1"},
    ),
}


def get_variant(name: str) -> Variant:
    try:
        return VARIANTS.get(name) or DIAGNOSTIC_VARIANTS[name]
    except KeyError:
        raise KeyError(f"unknown variant {name!r}; choose from {sorted({**VARIANTS, **DIAGNOSTIC_VARIANTS})}") from None
