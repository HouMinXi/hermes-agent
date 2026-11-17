"""Passive checks use the same release selection as explicit source updates."""

import json
from unittest.mock import Mock

import pytest

from hermes_cli import banner, source_check
from hermes_cli.source_releases import SourceTarget
from hermes_cli.update_channel import install_id
from hermes_cli.version_info import get_version_info


@pytest.mark.parametrize("channel", ["stable", "canary", "preview-from-r2"])
def test_release_channel_never_compares_main_or_reuses_main_cache(tmp_path, monkeypatch, channel):
    from hermes_constants import get_hermes_home

    root = tmp_path / "source"
    root.mkdir()
    (root / ".git").mkdir()
    monkeypatch.setenv("HERMES_INSTALL_ROOT", str(root))
    monkeypatch.delenv("HERMES_REVISION", raising=False)
    monkeypatch.setattr("hermes_cli.config.get_project_root", lambda: root)
    head = "a" * 40
    target = "b" * 40
    monkeypatch.setattr(source_check, "_git_stdout", lambda args, **kw: head if args == ["rev-parse", "HEAD"] else "https://github.com/example/fork.git")
    (get_hermes_home() / "config.yaml").write_text(json.dumps({
        "update": {"installs": {install_id(root): {"path": str(root), "channel": channel}}}
    }))
    (get_hermes_home() / ".update_check").write_text(json.dumps({
        "rev": None, "ver": get_version_info().derived_version,
        "head": head, "behind": 99, "ts": 10**12,
    }))
    resolve = Mock(return_value=SourceTarget(channel, channel, "example/fork", commit=target, version="1.2.3"))
    monkeypatch.setattr(source_check, "resolve_source_target", resolve)
    main = Mock(side_effect=AssertionError("release must not check a branch"))
    monkeypatch.setattr(source_check, "_branch_tip", main)
    status = source_check.check_for_updates(passive=True)
    assert status["behind"] == source_check.UPDATE_AVAILABLE_NO_COUNT
    resolve.assert_called_once_with(channel, ["git"], root, repository="example/fork", forward_only=False)
    main.assert_not_called()
    assert status["channel"] == channel
    assert status["targetSha"] == target
    # The selected release may be an ancestor (a requested canary → stable switch).
    # That is still a different release, not "already current" or "behind main".
    label = banner.format_banner_version_label()
    assert channel in label
    assert "upstream" not in label


def test_deferred_notice_waits_for_the_configured_probe(monkeypatch):
    """A probe_timeout above the old fixed 30s window would drop the deferred notice."""
    from hermes_cli import banner, config

    monkeypatch.setattr(config, "load_config", lambda: {"updates": {"probe_timeout": 90}})
    monkeypatch.setattr(banner, "_deferred_update_notice_started", False)
    waited = {}

    class Done:
        def wait(self, timeout=None):
            waited["timeout"] = timeout
            return False

    monkeypatch.setattr(banner, "_update_check_done", Done())
    spawned = {}
    monkeypatch.setattr(banner, "_daemon", lambda name, fn: spawned.setdefault("fn", fn))
    banner._defer_update_notice()
    spawned["fn"]()
    assert waited["timeout"] == 95.0


def test_update_notice_wait_clamps_with_the_probe(monkeypatch):
    from hermes_cli import banner, config

    monkeypatch.setattr(config, "load_config", lambda: {"updates": {"probe_timeout": 0}})
    assert banner._update_notice_wait() == 6.0


def test_update_notice_wait_falls_back_when_config_is_unreadable(monkeypatch):
    from hermes_cli import banner, config

    def boom():
        raise RuntimeError("config unavailable")

    monkeypatch.setattr(config, "load_config", boom)
    assert banner._update_notice_wait() == 30.0
