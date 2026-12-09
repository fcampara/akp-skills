from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import validate_knowledge as vk  # noqa: E402


def test_warn_missing_kind_on_service_without_kind(tmp_path: Path) -> None:
    services = tmp_path / "architecture" / "services"
    services.mkdir(parents=True)
    (services / "bare.md").write_text(
        "---\nid: svc:bare\ntype: service\ndomain: shopping\nlabel: bare\n---\n",
        encoding="utf-8",
    )
    (services / "ok.md").write_text(
        "---\nid: svc:ok\ntype: service\ndomain: shopping\nlabel: ok\nkind: frontend\n---\n",
        encoding="utf-8",
    )
    warns = vk.warn_missing_kind(tmp_path / "architecture")
    assert any("svc:bare" in w for w in warns)
    assert not any("svc:ok" in w for w in warns)


def test_warn_missing_kind_skips_non_service(tmp_path: Path) -> None:
    libs = tmp_path / "architecture" / "libs"
    libs.mkdir(parents=True)
    (libs / "util.md").write_text(
        "---\nid: lib:util\ntype: library\ndomain: shopping\nlabel: util\n---\n",
        encoding="utf-8",
    )
    assert vk.warn_missing_kind(tmp_path / "architecture") == []


def test_warn_missing_deploy_namespace_on_k8s_service(tmp_path: Path) -> None:
    services = tmp_path / "architecture" / "services"
    services.mkdir(parents=True)
    (services / "bff.md").write_text(
        "---\nid: svc:bff\ntype: service\ndomain: checkout\nlabel: bff\n"
        "kind: bff\nruntime: k8s\n---\n",
        encoding="utf-8",
    )
    (services / "ok.md").write_text(
        "---\nid: svc:ok\ntype: service\ndomain: checkout\nlabel: ok\n"
        "kind: bff\nruntime: k8s\ndeploy_namespace: corp-dig-booking\n---\n",
        encoding="utf-8",
    )
    (services / "libish.md").write_text(
        "---\nid: svc:tokens\ntype: service\ndomain: platform\nlabel: tokens\n"
        "kind: lib\nruntime: k8s\n---\n",
        encoding="utf-8",
    )
    (services / "local.md").write_text(
        "---\nid: svc:cli\ntype: service\ndomain: platform\nlabel: cli\n"
        "kind: api\nruntime: local\n---\n",
        encoding="utf-8",
    )
    warns = vk.warn_missing_deploy_namespace(tmp_path / "architecture")
    assert any("svc:bff" in w and "deploy_namespace" in w for w in warns)
    assert not any("svc:ok" in w for w in warns)
    assert not any("svc:tokens" in w for w in warns)
    assert not any("svc:cli" in w for w in warns)


def test_warn_missing_deploy_namespace_charts_path_without_runtime(
    tmp_path: Path,
) -> None:
    services = tmp_path / "architecture" / "services"
    services.mkdir(parents=True)
    (services / "front.md").write_text(
        "---\nid: svc:front\ntype: service\ndomain: shopping\nlabel: front\n"
        "kind: frontend\ncharts_path: kubernetes/\n---\n",
        encoding="utf-8",
    )
    warns = vk.warn_missing_deploy_namespace(tmp_path / "architecture")
    assert any("svc:front" in w for w in warns)
