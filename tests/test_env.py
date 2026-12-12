"""pipeline.env.load_env — `.env` 읽기."""

from pathlib import Path

from pipeline.env import load_env


def test_load_env_reads_pairs_and_strips_quotes(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "# 주석\n\nNAVER_HUB_CLIENT_ID=\"abc\"\nNAVER_HUB_CLIENT_SECRET='xyz'\nEMPTY=\n", "utf-8"
    )
    values = load_env(env)
    assert values == {"NAVER_HUB_CLIENT_ID": "abc", "NAVER_HUB_CLIENT_SECRET": "xyz", "EMPTY": ""}
