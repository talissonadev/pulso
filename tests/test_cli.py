from pathlib import Path

import pytest
from typer.testing import CliRunner

from pulso import __version__
from pulso.cli import app
from pulso.config import Settings
from pulso.messaging.base import MessagingError, SurveyMessage

runner = CliRunner()


@pytest.fixture
def workdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("PULSO_DATABASE_URL", f"sqlite:///{(tmp_path / 'cli.db').as_posix()}")
    for name in (
        "PULSO_ENV",
        "PULSO_MESSENGER",
        "PULSO_SECRET",
        "TYPEFORM_WEBHOOK_SECRET",
        "PULSO_RULES",
    ):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_demo_then_ranking_and_export(workdir: Path) -> None:
    out = workdir / "data" / "pulso.json"
    result = runner.invoke(app, ["demo", "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert out.exists()
    assert out.with_suffix(".js").exists()
    ranking = runner.invoke(app, ["ranking", "2026-11", "--scope", "ytd", "--role", "social_media"])
    assert ranking.exit_code == 0, ranking.output
    assert "/1100" in ranking.output
    exported = runner.invoke(app, ["export", "2026-03", "--out", str(workdir / "march.json")])
    assert exported.exit_code == 0, exported.output
    assert (workdir / "march.json").exists()


def test_dispatch_previews_with_numbers_masked(workdir: Path) -> None:
    assert runner.invoke(app, ["seed", "--months", "2"]).exit_code == 0
    result = runner.invoke(app, ["dispatch", "2026-03", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "previewed (nothing sent)" in result.output
    assert "+55009" not in result.output


def test_dispatch_sends_once(workdir: Path) -> None:
    assert runner.invoke(app, ["seed", "--months", "1"]).exit_code == 0
    first = runner.invoke(app, ["dispatch", "2026-02"])
    assert first.exit_code == 0, first.output
    again = runner.invoke(app, ["dispatch", "2026-02"])
    assert "2026-02: 0 sent" in again.output


def test_a_failed_dispatch_exits_with_an_error(
    workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken:
        def send(self, message: SurveyMessage) -> str:
            raise MessagingError("provider down")

    def broken(settings: Settings) -> Broken:
        return Broken()

    assert runner.invoke(app, ["seed", "--months", "1"]).exit_code == 0
    monkeypatch.setattr("pulso.cli.build_messenger", broken)
    result = runner.invoke(app, ["dispatch", "2026-02"])
    assert result.exit_code == 1
    assert "failed" in result.output


def test_empty_database_and_bad_input(workdir: Path) -> None:
    assert "No one to rank" in runner.invoke(app, ["ranking", "2026-11"]).output
    assert runner.invoke(app, ["ranking", "2026-13"]).exit_code == 2


def test_sample_data_is_refused_in_production(
    workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PULSO_ENV", "production")
    monkeypatch.setenv("PULSO_SECRET", "x" * 40)
    monkeypatch.setenv("TYPEFORM_WEBHOOK_SECRET", "hook")
    assert runner.invoke(app, ["seed"]).exit_code == 1
    assert runner.invoke(app, ["demo", "--out", str(workdir / "x.json")]).exit_code == 1


def test_init_and_version(workdir: Path) -> None:
    assert runner.invoke(app, ["init"]).exit_code == 0
    assert runner.invoke(app, ["version"]).output.strip() == __version__
