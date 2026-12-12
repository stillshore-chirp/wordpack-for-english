import asyncio
import math
import os
import time

import pytest
from fastapi.testclient import TestClient

from tests.firestore_fakes import FakeFirestoreClient
from tests.test_api import _reload_backend_app

_DEFAULT_P95_THRESHOLD_MS = 1500.0
_SAMPLE_COUNT = 20
_WARMUP_COUNT = 3


@pytest.fixture()
def firestore_client() -> FakeFirestoreClient:
    """各テストで独立した Firestore フェイクインスタンスを提供する。"""

    return FakeFirestoreClient()


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch, firestore_client: FakeFirestoreClient) -> TestClient:
    """パフォーマンステスト向けにバックエンドを再初期化してから TestClient を返す。"""

    backend_main = _reload_backend_app(monkeypatch, strict=False, firestore_client=firestore_client)
    return TestClient(backend_main.app)


def _read_threshold_ms() -> float:
    """閾値は CI/ステージングで調整できるよう環境変数から取得する。"""

    raw = os.getenv("API_P95_THRESHOLD_MS")
    if raw is None:
        return _DEFAULT_P95_THRESHOLD_MS
    try:
        value = float(raw)
    except ValueError as exc:
        raise AssertionError("API_P95_THRESHOLD_MS must be a number") from exc
    if value <= 0:
        raise AssertionError("API_P95_THRESHOLD_MS must be greater than 0")
    return value


def _calculate_p95(values_ms: list[float]) -> float:
    """p95 を計算し、外れ値に引っ張られすぎない中央値寄りの指標を得る。"""

    if not values_ms:
        raise AssertionError("p95 calculation requires at least one sample")
    ordered = sorted(values_ms)
    # p95 は「95% がこの値以下」なので、切り上げで過小評価を防ぐ。
    index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[index]


def _measure_endpoint(
    client: TestClient,
    *,
    method: str,
    path: str,
    payload: dict | None,
) -> list[float]:
    """Warm-up で初期化コストを吸収し、本計測は安定した指標を取る。"""

    for _ in range(_WARMUP_COUNT):
        response = client.request(method, path, json=payload)
        assert response.status_code == 200

    durations_ms: list[float] = []
    for _ in range(_SAMPLE_COUNT):
        started = time.perf_counter()
        response = client.request(method, path, json=payload)
        elapsed_ms = (time.perf_counter() - started) * 1000
        assert response.status_code == 200
        durations_ms.append(elapsed_ms)

    return durations_ms


@pytest.mark.parametrize(
    "label,method,path,payload",
    [
        ("healthz", "GET", "/healthz", None),
        ("word_packs", "GET", "/api/word/packs?limit=50", None),
        ("word_pack", "POST", "/api/word/pack", {"lemma": "converge"}),
    ],
)
def test_api_p95_under_threshold(
    client: TestClient, label: str, method: str, path: str, payload: dict | None
) -> None:
    """主要エンドポイントの p95 が閾値以下であることを検証する。"""

    if label == "word_packs":
        from backend.store import store

        # 再読み込み後にアプリが実際に参照しているフェイクへ投入する。
        assert isinstance(store._client, FakeFirestoreClient)
        collection = store._client.collection("word_packs")
        for index in range(500):
            collection.document(f"item-{index:04}").set({
                "lemma_label": f"Entry {index % 97:03}",
                "created_at": f"2026-01-{index % 28 + 1:02}T00:00:00Z",
                "updated_at": f"2026-02-{index % 17 + 1:02}T00:00:00Z",
                "examples_category_counts": {"Dev": index % 4},
                "metadata": {"owner_user_id": "test-user", "guest_public": index % 3 == 1},
                "data_core": '{"summary":"' + "x" * 8192 + '"}',
            })
        listing = client.get(path).json()
        assert listing["total"] == 500 and len(listing["items"]) == 50

    threshold_ms = _read_threshold_ms()
    samples_ms = _measure_endpoint(client, method=method, path=path, payload=payload)
    p95_ms = _calculate_p95(samples_ms)

    assert p95_ms <= threshold_ms, (
        f"p95 latency regression detected: endpoint={label} p95={p95_ms:.2f}ms "
        f"threshold={threshold_ms:.2f}ms"
    )


def test_synchronous_list_read_runs_outside_event_loop(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from backend.store import store

    calls = []

    def read_rows(*args):
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        calls.append(True)
        return []

    monkeypatch.setattr(store, "list_all_word_packs_with_flags", read_rows)
    monkeypatch.setattr(store, "list_all_owned_word_packs_with_flags", read_rows)
    assert client.get("/api/word/packs").status_code == 200
    assert calls == [True]
