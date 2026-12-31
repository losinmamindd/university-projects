"""Veri klasörü araçları ve az kişili (3-4) LOSO testleri."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import sentetik
from supheli import dataset, evaluate, veri_araclari as va


def _bos_videolar(klasor: Path, n: int, onek="VID_20261215_"):
    klasor.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (klasor / f"{onek}{i:06d}.mp4").write_bytes(b"x")


def test_adlandir_plan_ve_uygula(tmp_path):
    _bos_videolar(tmp_path, 40)
    plan = va.adlandir_plan(tmp_path, kisi=3)
    assert plan.yeni.iloc[0] == "kisi03_N1_t1.mp4"
    assert plan.yeni.iloc[5] == "kisi03_N2_t1.mp4"
    assert plan.yeni.iloc[-1] == "kisi03_S4_t5.mp4"
    assert all(dataset.NAME_RE.match(Path(y).stem) for y in plan.yeni)
    va.adlandir_uygula(tmp_path, plan)
    assert (tmp_path / "kisi03_S4_t5.mp4").exists() and (tmp_path / "adlandirma_kaydi.csv").exists()


def test_adlandir_eksik_cekimde_hata(tmp_path):
    _bos_videolar(tmp_path, 39)
    with pytest.raises(ValueError):
        va.adlandir_plan(tmp_path, kisi=1)


def test_hazir_set_hazirla_dengeli_gruplar(tmp_path):
    _bos_videolar(tmp_path / "Normal", 88, "n")
    _bos_videolar(tmp_path / "Shoplifting", 87, "s")
    t = va.hazir_set_hazirla(tmp_path / "Normal", tmp_path / "Shoplifting", tmp_path / "hedef", n_grup=5)
    assert len(t) == 175
    sayim = t.groupby(["grup", "sinif"]).size().unstack()
    assert sayim.values.min() >= 17 and sayim.values.max() <= 18
    adlar = [p.stem for p in (tmp_path / "hedef").glob("*.mp4")]
    assert len(adlar) == 175 and all(dataset.NAME_RE.match(a) for a in adlar)
    assert dataset.parse_name("kisi02_S0_t4")["etiket"] == 1


def test_paket_yap_ve_ac(tmp_path):
    sentetik.write_dataset(tmp_path / "isk", n_persons=1, reps=1, seed=0, codes=["N1", "S1"])
    (tmp_path / "ozellikler.csv").write_text("a\n1\n")
    z = va.paket_yap(tmp_path / "isk", [tmp_path / "ozellikler.csv"], tmp_path / "p.zip")
    assert va.paket_ac(z, tmp_path / "yeni") == 2


@pytest.mark.parametrize("n_kisi", [3, 4])
def test_az_kisiyle_loso_ve_ic_ice_ayar(tmp_path, n_kisi):
    sentetik.write_dataset(tmp_path, n_persons=n_kisi, reps=2, seed=1, codes=va.CEKIM_SIRASI)
    df = dataset.build_feature_table(tmp_path)
    cols = evaluate.feature_columns(df)
    assert df.kisi.nunique() == n_kisi and set(df.hareket) == set(va.CEKIM_SIRASI)
    tablo, preds, _ = evaluate.compare_models_full(df, cols, evaluate.make_models(cols=cols))
    assert len(tablo) == 8                                   # 7 sınıflandırıcı + kural tabanlı
    assert tablo["yanlis_alarm_Z"].isna().all()               # Z hareketi yok
    ayarli = evaluate.compare_models(df, cols, {"SVM": evaluate.make_tuned_models()["SVM (ayarlı)"]})
    assert np.isfinite(ayarli.f1.iloc[0])
