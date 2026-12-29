"""Cold Vercel workers need the same lab files, never a copy of private keys."""
from types import SimpleNamespace

from app.services import demo


def test_shared_lab_restores_only_registered_assets(tmp_path, monkeypatch):
    dirs = {name + "_dir": tmp_path / name for name in ("datasets", "models", "baselines")}
    monkeypatch.setattr(demo, "settings", SimpleNamespace(home=tmp_path, **dirs))
    paths = {"d": tmp_path / "datasets/d", "m": tmp_path / "models/m.onnx",
             "b": tmp_path / "baselines/b.npz"}
    db = SimpleNamespace(get=lambda cls, uid: SimpleNamespace(path=str(paths[uid])))
    state = {"datasets": {"reference": "d"}, "models": {"clean": "m"}, "baseline": "b"}
    files = [paths["d"] / "forest/sample.png", paths["d"] / "manifest.sig", paths["m"], paths["b"]]
    private = tmp_path / "keys/private"
    for path in files + [private]:
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(path.name.encode())
    data = demo._snapshot(db, state)
    private.unlink()
    for _ in range(2):
        for path in files:
            path.unlink()
        assert demo._restore_snapshot(data) == state
        assert all(p.read_bytes() == p.name.encode() for p in files)
        assert not private.exists()
