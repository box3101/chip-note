import backtest as bt
import oos
from test_rules import frame


def test_chain_entry_ignores_season(monkeypatch):
    monkeypatch.setattr(bt, "season_ok", lambda *a: False)  # 계절이 막아도 진입해야 함
    df = frame([10.0] * 20 + [12.0] + [12.0] * 100)
    feats = bt.features(df)
    feats["turn"][:] = True
    assert oos.chain_entry(df, 15, feats) == 21
