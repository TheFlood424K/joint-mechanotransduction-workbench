"""Configuration management for the Mechanotransduction Workbench."""

import os
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from urllib.parse import urlparse

import httpx
from pydantic import Field, PrivateAttr
from pydantic_settings import BaseSettings, SettingsConfigDict


@dataclass(frozen=True)
class LLMEndpoint:
    """Resolved connection details for the active LLM provider."""

    base_url: str
    api_key: str | None
    model: str


# ─── MCC auto-detection ───────────────────────────────────────────────────────

#: Default base URL of a local MyClaudeCode (MCC) proxy.
DEFAULT_MCC_BASE_URL = "http://127.0.0.1:8082/v1"

#: Per-candidate probe budget for MCC detection (seconds).
MCC_PROBE_TIMEOUT = 1.5

#: How long a detection result is reused before probing again (seconds).
MCC_DETECTION_CACHE_TTL = 10.0

_LOCALHOST_NAMES = frozenset({"127.0.0.1", "localhost", "::1"})


class MCCStatus(str, Enum):
    """Outcome of probing for a local MCC instance."""

    READY = "ready"  # Instance responded and is usable.
    NEEDS_KEY = "needs_key"  # Instance is reachable but rejected the request (401/403).
    NOT_FOUND = "not_found"  # Nothing usable responded.


@dataclass(frozen=True)
class MCCDetection:
    """Result of an MCC detection probe."""

    status: MCCStatus
    base_url: str | None  # Candidate that responded (READY / NEEDS_KEY).
    model: str | None  # First model id reported by a READY instance.
    detail: str


def _is_localhost_url(url: str) -> bool:
    try:
        host = urlparse(url).hostname
    except ValueError:
        return False
    return host in _LOCALHOST_NAMES


def detect_mcc(
    base_url: str | None = None,
    api_key: str | None = None,
    *,
    timeout: float = MCC_PROBE_TIMEOUT,
    transport: httpx.BaseTransport | None = None,
) -> MCCDetection | None:
    """Probe localhost candidates for a running MCC instance.

    Candidates are ``base_url`` followed by the default MCC base URL,
    probed in that order. Each candidate is checked with
    ``GET {base}/models`` on the OpenAI-compatible surface, sending
    ``api_key`` as a Bearer token when one is configured.

    Returns an :class:`MCCDetection`, or ``None`` when detection does not
    apply: a configured ``base_url`` pointing at a non-localhost address
    is an explicit choice of instance, so no local candidate is probed
    instead of it.
    """
    if base_url and not _is_localhost_url(base_url):
        return None
    candidates: list[str] = []
    for candidate in (base_url, DEFAULT_MCC_BASE_URL):
        if not candidate:
            continue
        normalized = candidate.rstrip("/")
        if normalized not in candidates and _is_localhost_url(normalized):
            candidates.append(normalized)
    if not candidates:
        return None

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    for candidate in candidates:
        try:
            with httpx.Client(timeout=timeout, transport=transport) as client:
                response = client.get(f"{candidate}/models", headers=headers)
        except httpx.HTTPError:
            continue
        if response.status_code == 200:
            model: str | None = None
            try:
                entries = response.json().get("data") or []
                if entries and isinstance(entries[0], dict):
                    model = entries[0].get("id")
            except (ValueError, AttributeError):
                model = None
            return MCCDetection(
                status=MCCStatus.READY,
                base_url=candidate,
                model=model,
                detail=f"MCC instance responded at {candidate}.",
            )
        if response.status_code in (401, 403):
            return MCCDetection(
                status=MCCStatus.NEEDS_KEY,
                base_url=candidate,
                model=None,
                detail=f"MCC instance at {candidate} requires an API key.",
            )
    return MCCDetection(
        status=MCCStatus.NOT_FOUND,
        base_url=None,
        model=None,
        detail="No MCC instance responded on localhost.",
    )


# ─── MCC's own .env file (API key auto-detection) ─────────────────────────────

#: Variable names tried, in order, when reading the client token out of
#: MCC's own .env file. Per MCC's own documentation (.env.example in
#: FiredMosquito831/my-claude-code), the token a client presents to
#: MCC's /v1 surface is ANTHROPIC_AUTH_TOKEN; the remaining names are
#: fallbacks in case a build names it differently. ANTHROPIC_API_KEY is
#: deliberately NOT in this list: in MCC's .env that variable is MCC's
#: upstream Anthropic provider key — a different credential, which a
#: client must never send to the proxy.
MCC_ENV_KEY_NAMES = (
    "ANTHROPIC_AUTH_TOKEN",
    "MCC_API_KEY",
    "MCC_TOKEN",
    "MCC_PROXY_TOKEN",
    "API_KEY",
    "PROXY_TOKEN",
    "AUTH_TOKEN",
    "MCC_KEY",
    "MCC_ACCESS_TOKEN",
    "ACCESS_TOKEN",
    "OPENAI_API_KEY",
)

#: Locations of MCC's .env relative to a user profile / home directory.
_MCC_ENV_SUBPATHS = (
    ".mcc/.env",
    ".myclaudecode/.env",
    ".config/mcc/.env",
    ".config/myclaudecode/.env",
)
_MCC_ENV_SUBPATHS_WINDOWS = _MCC_ENV_SUBPATHS + (
    "AppData/Local/MCC/.env",
    "AppData/Local/MyClaudeCode/.env",
    "AppData/Roaming/MCC/.env",
    "AppData/Roaming/MyClaudeCode/.env",
)

#: On Alex's machine MCC runs under this Windows account, not his normal
#: one, so its profile is searched ahead of the current user's.
_MCC_WINDOWS_PROFILE = "ADMIN_malex"


def _is_admin_windows() -> bool:
    """The raw Windows elevation check (split out for testability)."""
    import ctypes

    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def is_windows_admin() -> bool:
    """Whether this process runs elevated (Windows Administrator).

    Always False off Windows, where elevation does not apply; also
    False when the Windows check itself fails — callers treat "not
    known to be elevated" as "not elevated".
    """
    if os.name != "nt":
        return False
    try:
        return _is_admin_windows()
    except Exception:
        return False


def mcc_env_file_candidates(
    override: str | None = None,
    *,
    homes: list[Path] | None = None,
    windows: bool | None = None,
) -> list[Path]:
    """Ordered candidate paths for MCC's own .env file.

    An explicit ``override`` (the MCC_ENV_FILE setting) is the only
    candidate when given. Otherwise the search covers MCC's likely
    config locations under each user profile: on Windows the
    ADMIN_malex profile first (that is the account MCC runs under),
    then the current user's profile; elsewhere just the current home.
    """
    if override:
        return [Path(override).expanduser()]
    if windows is None:
        windows = os.name == "nt"
    if homes is None:
        homes = [Path.home()]
        if windows:
            admin_home = Path("C:/Users") / _MCC_WINDOWS_PROFILE
            if admin_home not in homes:
                homes = [admin_home, *homes]
    subpaths = _MCC_ENV_SUBPATHS_WINDOWS if windows else _MCC_ENV_SUBPATHS
    candidates = [home / sub for home in homes for sub in subpaths]
    # MCC_CONFIG_DIR pins MCC's config directory (a shell environment
    # variable, per MCC's docs); its .env outranks the profile guesses.
    config_dir = os.environ.get("MCC_CONFIG_DIR")
    if config_dir:
        candidates.insert(0, Path(config_dir).expanduser() / ".env")
    return candidates


def _read_env_file(path: Path) -> tuple[dict[str, str], bool]:
    """Read and parse a .env file, reporting permission blocks.

    Returns ``(values, blocked)``. ``blocked`` is True when the file
    could not be read because of permissions — the signature of MCC's
    .env sitting under another Windows user's profile (e.g.
    ``C:\\Users\\ADMIN_malex``) while the workbench runs unelevated as
    a different user. A simply missing file is not blocked.
    """
    try:
        raw = path.read_bytes()
    except PermissionError:
        return {}, True
    except OSError:
        return {}, False
    # MCC's .env lives on Windows, where editors and PowerShell often save
    # text files as UTF-16 (with or without a BOM). A plain UTF-8 read
    # turns those into NUL-padded garbage in which no key name ever
    # matches, so sniff the encoding before decoding.
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in raw[:64]:
        text = raw.decode("utf-16", errors="replace")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        name, _, value = line.partition("=")
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name:
            values[name] = value
    return values, False


def _parse_env_file(path: Path) -> dict[str, str]:
    """Parse a .env file into a dict; missing/unreadable files give {}."""
    values, _blocked = _read_env_file(path)
    return values


@dataclass(frozen=True)
class MCCEnvKeyResult:
    """Outcome of looking for the MCC API key in MCC's own .env file."""

    key: str | None
    blocked: bool  # No key found, but a candidate file exists yet is unreadable (permissions).


def probe_mcc_env_key(
    override: str | None = None,
    *,
    candidates: list[Path] | None = None,
) -> MCCEnvKeyResult:
    """Look for the MCC API key in MCC's own .env file.

    Candidates are tried in order; the first file that holds one of
    MCC_ENV_KEY_NAMES with a non-empty value wins. ``blocked`` in the
    result is True when no key was found but at least one candidate
    file existed yet could not be read for permission reasons — the
    state the admin launcher (scripts/start-workbench-admin.ps1)
    exists to fix. A blocked candidate does not stop the search: a
    later readable candidate can still yield the key.
    """
    if candidates is None:
        candidates = mcc_env_file_candidates(override)
    blocked = False
    for path in candidates:
        values, file_blocked = _read_env_file(path)
        blocked = blocked or file_blocked
        for name in MCC_ENV_KEY_NAMES:
            value = values.get(name)
            if value:
                return MCCEnvKeyResult(key=value, blocked=False)
    return MCCEnvKeyResult(key=None, blocked=blocked)


def probe_mcc_env_values(
    names: tuple[str, ...],
    override: str | None = None,
    *,
    candidates: list[Path] | None = None,
) -> dict[str, str]:
    """First-seen values for ``names`` across MCC's .env candidates.

    Candidates are tried in order; for each name, the first candidate
    file holding a non-empty value wins. Used for MCC's own server
    settings (PORT / HOST / MODEL) so the workbench can follow the
    instance's actual configuration instead of assuming the defaults.
    """
    if candidates is None:
        candidates = mcc_env_file_candidates(override)
    found: dict[str, str] = {}
    for path in candidates:
        values, _blocked = _read_env_file(path)
        for name in names:
            if name not in found and values.get(name):
                found[name] = values[name]
        if len(found) == len(names):
            break
    return found


def load_mcc_env_key(
    override: str | None = None,
    *,
    candidates: list[Path] | None = None,
) -> str | None:
    """Read the MCC API key from MCC's own .env file, if one is found.

    Candidates are tried in order; the first file that exists and holds
    one of MCC_ENV_KEY_NAMES with a non-empty value wins. Returns None
    when no candidate yields a key. The key is only ever returned to the
    caller for use as a credential — never logged or echoed.
    """
    return probe_mcc_env_key(override, candidates=candidates).key


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Project paths
    project_root: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent)
    data_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent / "data")

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/mechanotransduction.db"
    vector_db_path: str = "./data/vectors.db"

    # NCBI PubMed
    ncbi_api_key: str | None = None
    ncbi_email: str | None = None
    pubmed_rate_limit: float = 3.0

    # Semantic Scholar
    semantic_scholar_api_key: str | None = None
    semantic_scholar_rate_limit: float = 10.0

    # LLM Providers
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None

    # Active LLM provider: "mcc" (default, MyClaudeCode proxy), "ollama", or "auto"
    # ("auto" uses a detected local MCC instance when one is available and
    # falls back to the local endpoint otherwise)
    llm_provider: str = "mcc"

    # Local LLM (Ollama) - optional
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # Local LLM Endpoint (OpenAI-compatible, e.g. Qwen on NPU) - deprecated, use MCC
    llm_base_url: str = "http://127.0.0.1:50191/v1"
    llm_model: str = "qwen2.5-1.5b-instruct-qnn-npu"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 4096
    llm_timeout: float = 120.0

    # MyClaudeCode (MCC) local LLM proxy (OpenAI-compatible)
    mcc_base_url: str = DEFAULT_MCC_BASE_URL
    mcc_api_key: str | None = None
    mcc_model: str | None = None
    # Explicit path to MCC's own .env file (MCC_ENV_FILE). When unset,
    # the standard candidate locations are searched (see
    # mcc_env_file_candidates) and the key is read from MCC's file.
    mcc_env_file: str | None = None

    # MCC auto-detection state (runtime only, never loaded from env)
    _mcc_detection_cache: tuple[float, MCCDetection | None] | None = PrivateAttr(
        default=None
    )
    _mcc_manual_entry: bool = PrivateAttr(default=False)
    _mcc_env_key_loaded: bool = PrivateAttr(default=False)
    _mcc_env_key: str | None = PrivateAttr(default=None)
    _mcc_env_blocked: bool = PrivateAttr(default=False)
    _mcc_env_values: dict[str, str] | None = PrivateAttr(default=None)

    # Embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # Application
    log_level: str = "INFO"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure data directory exists
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def detect_mcc_instance(self, *, refresh: bool = False) -> MCCDetection | None:
        """Detect a local MCC instance, caching the result briefly.

        Returns ``None`` when detection does not apply (the configured
        MCC base URL is not a localhost address).
        """
        now = time.monotonic()
        if not refresh and self._mcc_detection_cache is not None:
            cached_at, cached = self._mcc_detection_cache
            if now - cached_at < MCC_DETECTION_CACHE_TTL:
                return cached
        result = detect_mcc(
            base_url=self.effective_mcc_base_url(),
            api_key=self.effective_mcc_api_key(),
        )
        self._mcc_detection_cache = (now, result)
        return result

    def mcc_env_file_key(self) -> str | None:
        """The MCC API key read from MCC's own .env file (cached).

        The file is located via the MCC_ENV_FILE override when set,
        otherwise via the standard candidate locations. Returns None
        when no candidate file holds a key. The load also records
        whether a candidate file was found but unreadable — see
        :attr:`mcc_env_file_blocked`.
        """
        if not self._mcc_env_key_loaded:
            result = probe_mcc_env_key(self.mcc_env_file)
            self._mcc_env_key = result.key
            self._mcc_env_blocked = result.blocked
            self._mcc_env_key_loaded = True
        return self._mcc_env_key

    @property
    def mcc_env_file_blocked(self) -> bool:
        """True when MCC's .env exists but could not be read.

        That is the state when the file sits under another Windows
        user's profile (MCC runs as ADMIN_malex on Alex's machine)
        and this process is not elevated: the file is there, but the
        ACL denies the read. Running the workbench via
        scripts/start-workbench-admin.ps1 makes the same candidate
        search succeed. Ensures the (cached) load has run before
        answering.
        """
        self.mcc_env_file_key()
        return self._mcc_env_blocked

    def effective_mcc_api_key(self) -> str | None:
        """The MCC API key to use, in precedence order.

        A key configured directly on the settings (from the process
        environment, this project's .env, or a manual runtime entry)
        wins; MCC's own .env file only fills the gap when none is set.

        When the user has explicitly entered/cleared connection details
        via /model/config (``_mcc_manual_entry`` is True), the env-file
        fallback is disabled — the caller gets exactly what was set.
        """
        if self._mcc_manual_entry:
            return self.mcc_api_key
        return self.mcc_api_key or self.mcc_env_file_key()

    def mcc_env_file_values(self) -> dict[str, str]:
        """MCC's own server settings (PORT / HOST / MODEL) from its .env.

        Read from the same located .env file as the client token
        (cached). Empty when MCC's file does not define them — the
        documented defaults (127.0.0.1:8082) then apply.
        """
        if self._mcc_env_values is None:
            self._mcc_env_values = probe_mcc_env_values(
                ("PORT", "HOST", "MODEL"), self.mcc_env_file
            )
        return self._mcc_env_values

    def effective_mcc_base_url(self) -> str:
        """The MCC base URL to use.

        An explicitly configured (non-default) mcc_base_url wins.
        Otherwise a PORT / HOST pair from MCC's own .env is followed,
        so an instance running on a non-default port is still found;
        failing both, the documented default applies.
        """
        if self.mcc_base_url != DEFAULT_MCC_BASE_URL:
            return self.mcc_base_url
        values = self.mcc_env_file_values()
        port = values.get("PORT")
        host = values.get("HOST")
        if port or host:
            if host in ("0.0.0.0", "::"):
                host = "127.0.0.1"
            return f"http://{host or '127.0.0.1'}:{port or '8082'}/v1"
        return self.mcc_base_url

    def note_mcc_manual_entry(self) -> None:
        """Record that MCC connection details were entered manually.

        Manually entered values (e.g. submitted through /model/config)
        count as explicit configuration: auto-detection no longer
        overrides them. Also invalidates the detection cache so the
        next probe reflects the entered values.
        """
        self._mcc_manual_entry = True
        self._mcc_detection_cache = None
        self._mcc_env_key_loaded = False
        self._mcc_env_key = None
        self._mcc_env_blocked = False
        self._mcc_env_values = None

    def persist_mcc_settings(self, env_path: str | Path | None = None) -> None:
        """Persist MCC settings (base_url, api_key, model) to the .env file.

        This ensures settings survive server restarts. The .env file is
        the same one pydantic-settings reads on startup.
        """
        import os
        import sys
        import tempfile
        # Skip persistence during tests to avoid test pollution
        if (
            os.environ.get("PYTEST_CURRENT_TEST")
            or os.environ.get("TESTING")
            or "pytest" in sys.modules
            or "unittest" in sys.modules
            or any("test" in arg.lower() for arg in sys.argv)
        ):
            return
        from pathlib import Path
        env_file = Path(env_path) if env_path else Path(self.project_root) / ".env"
        env_file = env_file.resolve()

        # Security: verify the resolved path is within the allowed directory
        allowed_base = Path(self.project_root).resolve()
        try:
            env_file.relative_to(allowed_base)
        except ValueError:
            raise ValueError(f"Path {env_file} is outside allowed directory {allowed_base}")

        # Read existing .env content
        lines = []
        if env_file.exists():
            try:
                content = env_file.read_text(encoding="utf-8")
                lines = content.splitlines()
            except OSError:
                lines = []

        # Helper to update or add a key
        def update_key(key: str, value: str | None) -> None:
            new_line = f"{key}={value}" if value is not None else None
            found = False
            for i, line in enumerate(lines):
                if line.strip() and not line.strip().startswith("#") and "=" in line:
                    k, _, _ = line.partition("=")
                    if k.strip() == key:
                        if new_line is not None:
                            lines[i] = new_line
                        else:
                            lines.pop(i)
                        found = True
                        break
            if not found and new_line is not None:
                lines.append(new_line)

        # Persist MCC settings
        update_key("MCC_BASE_URL", self.mcc_base_url if self.mcc_base_url != DEFAULT_MCC_BASE_URL else None)
        update_key("MCC_API_KEY", self.mcc_api_key)
        update_key("MCC_MODEL", self.mcc_model)
        update_key("LLM_PROVIDER", self.llm_provider if self.llm_provider != "mcc" else None)

        # Write back with secure permissions (0o600)
        content = "\n".join(lines) + ("\n" if lines else "")
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            dir=env_file.parent,
            delete=False,
            prefix=env_file.name + '.',
            suffix='.tmp'
        ) as tf:
            tf.write(content)
            temp_path = tf.name
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, env_file)

    def persist_llm_settings(self, env_path: str | Path | None = None) -> None:
        """Persist all LLM provider settings to the .env file.

        Covers local, mcc, ollama, and auto providers.
        """
        import os
        import sys
        import tempfile
        # Skip persistence during tests to avoid test pollution
        if (
            os.environ.get("PYTEST_CURRENT_TEST")
            or os.environ.get("TESTING")
            or "pytest" in sys.modules
            or "unittest" in sys.modules
            or any("test" in arg.lower() for arg in sys.argv)
        ):
            return
        from pathlib import Path
        env_file = Path(env_path) if env_path else Path(self.project_root) / ".env"
        env_file = env_file.resolve()

        # Security: verify the resolved path is within the allowed directory
        allowed_base = Path(self.project_root).resolve()
        try:
            env_file.relative_to(allowed_base)
        except ValueError:
            raise ValueError(f"Path {env_file} is outside allowed directory {allowed_base}")

        # Read existing .env content
        lines = []
        if env_file.exists():
            try:
                content = env_file.read_text(encoding="utf-8")
                lines = content.splitlines()
            except OSError:
                lines = []

        # Helper to update or add a key
        def update_key(key: str, value: str | None) -> None:
            new_line = f"{key}={value}" if value is not None else None
            found = False
            for i, line in enumerate(lines):
                if line.strip() and not line.strip().startswith("#") and "=" in line:
                    k, _, _ = line.partition("=")
                    if k.strip() == key:
                        if new_line is not None:
                            lines[i] = new_line
                        else:
                            lines.pop(i)
                        found = True
                        break
            if not found and new_line is not None:
                lines.append(new_line)

        # Persist all LLM settings
        update_key("LLM_PROVIDER", self.llm_provider if self.llm_provider != "mcc" else None)
        update_key("LLM_BASE_URL", self.llm_base_url if self.llm_base_url != "http://127.0.0.1:50191/v1" else None)
        update_key("LLM_MODEL", self.llm_model if self.llm_model != "qwen2.5-1.5b-instruct-qnn-npu" else None)
        update_key("LLM_TEMPERATURE", str(self.llm_temperature) if self.llm_temperature != 0.1 else None)
        update_key("LLM_MAX_TOKENS", str(self.llm_max_tokens) if self.llm_max_tokens != 4096 else None)
        update_key("LLM_TIMEOUT", str(self.llm_timeout) if self.llm_timeout != 120.0 else None)
        update_key("MCC_BASE_URL", self.mcc_base_url if self.mcc_base_url != DEFAULT_MCC_BASE_URL else None)
        update_key("MCC_API_KEY", self.mcc_api_key)
        update_key("MCC_MODEL", self.mcc_model)
        update_key("OLLAMA_BASE_URL", self.ollama_base_url if self.ollama_base_url != "http://localhost:11434" else None)
        update_key("OLLAMA_MODEL", self.ollama_model if self.ollama_model != "llama3.1:8b" else None)

        # Write back with secure permissions (0o600)
        content = "\n".join(lines) + ("\n" if lines else "")
        with tempfile.NamedTemporaryFile(
            mode='w',
            encoding='utf-8',
            dir=env_file.parent,
            delete=False,
            prefix=env_file.name + '.',
            suffix='.tmp'
        ) as tf:
            tf.write(content)
            temp_path = tf.name
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, env_file)

    def _mcc_configured_endpoint(
        self,
        base_url: str | None = None,
        model: str | None = None,
    ) -> LLMEndpoint:
        """The MCC endpoint from configuration, with optional overrides."""
        return LLMEndpoint(
            base_url=base_url or self.effective_mcc_base_url(),
            api_key=self.effective_mcc_api_key(),
            model=model
            or self.mcc_model
            or self.mcc_env_file_values().get("MODEL")
            or self.llm_model,
        )

    def _resolve_mcc(self) -> LLMEndpoint:
        """Resolve the "mcc" provider, auto-detecting when unconfigured.

        Explicit configuration — an API key (including one detected
        from MCC's own .env file), or values entered manually through
        /model/config — always wins. Otherwise a detected READY
        instance is auto-connected (its base URL, and its reported model
        when no model is configured); a NEEDS_KEY instance still supplies
        the base URL so a key entered later reaches the right place.
        """
        if self.effective_mcc_api_key() is not None or self._mcc_manual_entry:
            return self._mcc_configured_endpoint()
        detection = self.detect_mcc_instance()
        if detection is not None and detection.status is MCCStatus.READY:
            return self._mcc_configured_endpoint(
                base_url=detection.base_url,
                model=self.mcc_model or detection.model,
            )
        if detection is not None and detection.status is MCCStatus.NEEDS_KEY:
            return self._mcc_configured_endpoint(base_url=detection.base_url)
        return self._mcc_configured_endpoint()

    def _resolve_auto(self) -> LLMEndpoint:
        """Resolve the "auto" provider: MCC when detected, else local."""
        if self.effective_mcc_api_key() is not None or self._mcc_manual_entry:
            return self._mcc_configured_endpoint()
        detection = self.detect_mcc_instance()
        if detection is not None and detection.status in (
            MCCStatus.READY,
            MCCStatus.NEEDS_KEY,
        ):
            return self._mcc_configured_endpoint(
                base_url=detection.base_url,
                model=self.mcc_model or detection.model,
            )
        return LLMEndpoint(
            base_url=self.llm_base_url,
            api_key=None,
            model=self.llm_model,
        )

    def active_llm(self) -> LLMEndpoint:
        """Resolve the active LLM provider to connection details.

        Returns the (base_url, api_key, model) for the provider selected
        by ``llm_provider``: "local" (the default OpenAI-compatible
        endpoint), "mcc" (MyClaudeCode proxy, auto-detected on localhost
        when not explicitly configured), "ollama", or "auto" (MCC when a
        local instance is detected, otherwise the local endpoint).
        """
        provider = self.llm_provider.strip().lower()
        if provider == "local":
            return LLMEndpoint(
                base_url=self.llm_base_url,
                api_key=None,
                model=self.llm_model,
            )
        if provider == "mcc":
            return self._resolve_mcc()
        if provider == "auto":
            return self._resolve_auto()
        if provider == "ollama":
            return LLMEndpoint(
                base_url=self.ollama_base_url.rstrip("/") + "/v1",
                api_key=None,
                model=self.ollama_model,
            )
        raise ValueError(
            f"Unknown LLM provider: {self.llm_provider!r}. "
            "Expected one of: 'local', 'mcc', 'ollama', 'auto'."
        )


# Global settings instance
settings = Settings()
