"""
Configuration loader — reads config.yaml and provides defaults.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


@dataclass
class BenchmarkConfig:
    name: str = "Benchmark apartment"
    price_per_m2: int = 9041


@dataclass
class Config:
    # Paths (resolved relative to project root)
    root_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent)
    reports_dir: Path = field(default=None)
    logs_dir: Path = field(default=None)
    db_path: Path = field(default=None)
    criteria_file: Path = field(default=None)

    # Funda search
    search_url: str = ""

    # Claude
    claude_model: str = "claude-sonnet-4-20250514"
    anthropic_api_key: str = ""

    # Benchmark
    benchmark: BenchmarkConfig = field(default_factory=BenchmarkConfig)

    # Scraping
    min_delay: float = 2.0
    max_delay: float = 5.0

    # Report
    tier_split_bedrooms: int = 2

    def __post_init__(self):
        if self.reports_dir is None:
            self.reports_dir = self.root_dir / "reports"
        if self.logs_dir is None:
            self.logs_dir = self.root_dir / "logs"
        if self.db_path is None:
            self.db_path = self.root_dir / "funda_listings.db"
        if self.criteria_file is None:
            self.criteria_file = self.root_dir / "house_search_instructions.txt"

        # Ensure output dirs exist
        self.reports_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)


def load_config(config_path: Path = None) -> Config:
    """
    Load configuration from a YAML file. Falls back to defaults if no file found.
    Looks for config.yaml in the project root by default.
    """
    root_dir = Path(__file__).parent.parent

    if config_path is None:
        config_path = root_dir / "config.yaml"

    raw = {}
    if config_path.exists():
        if not HAS_YAML:
            raise ImportError(
                "config.yaml found but PyYAML is not installed. "
                "Run: pip install pyyaml"
            )
        with open(config_path, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

    # Build benchmark config
    bm_raw = raw.get("benchmark", {})
    benchmark = BenchmarkConfig(
        name=bm_raw.get("name", BenchmarkConfig.name),
        price_per_m2=bm_raw.get("price_per_m2", BenchmarkConfig.price_per_m2),
    )

    # Resolve API key from env var name
    api_key_env = raw.get("anthropic_api_key_env", "ANTHROPIC_API_KEY")
    api_key = os.environ.get(api_key_env, "")

    # Resolve criteria file path
    criteria_rel = raw.get("criteria_file", "house_search_instructions.txt")
    criteria_path = root_dir / criteria_rel

    cfg = Config(
        root_dir=root_dir,
        search_url=raw.get("search_url", "").replace("\n", "").replace(" ", ""),
        criteria_file=criteria_path,
        claude_model=raw.get("claude_model", Config.claude_model),
        anthropic_api_key=api_key,
        benchmark=benchmark,
        min_delay=raw.get("min_delay", Config.min_delay),
        max_delay=raw.get("max_delay", Config.max_delay),
        tier_split_bedrooms=raw.get("tier_split_bedrooms", Config.tier_split_bedrooms),
    )

    return cfg
