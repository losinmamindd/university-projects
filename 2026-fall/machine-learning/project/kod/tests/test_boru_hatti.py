"""Boru hattı testleri (sentetik veriyle). Çalıştırma: kod/ klasöründe `python -m pytest -q`."""

import numpy as np
import pandas as pd
import pytest

import sentetik
from supheli import dataset, evaluate, features, pipeline, preprocess
from supheli.landmarks import L_HIP, R_HIP, assign_hands


# ---------------------------------------------------------------- dosya adı
def test_dosya_adi_okunur():
    m = dataset.parse_name("kisi7_Z2_t1_k2.mp4")
    assert m["kisi"] == "kisi07" and m["hareket"] == "Z2" and m["kamera"] == 2 and m["etiket"] == 0
    assert dataset.parse_name("kisi01_S1_t2.npz")["etiket"] == 1


def test_kurala_uymayan_ad_reddedilir():
    with pytest.raises(ValueError):
        dataset.parse_name("video_001.mp4")


# ---------------------------------------------------------------- ön işleme
def test_kisa_bosluk_doldurulur_uzun_bosluk_kalir():
    a = np.arange(20, dtype=np.float32)
    a[3:5] = np.nan          # 2 karelik boşluk
    a[8:16] = np.nan         # 8 karelik boşluk
    out = preprocess.interpolate_gaps(a, max_gap=5)
    assert np.allclose(out[3:5], [3, 4])
    assert np.isnan(out[8:16]).all()


def test_normalize_boy_ve_konumdan_bagimsiz():
    rng = np.random.default_rng(0)
    p = sentetik.make_person(rng)
    seq1 = sentetik.make_clip("N1", np.random.default_rng(5), p)
    p2 = dict(p, scale=p["scale"] * 1.3, x0=p["x0"] + 0.1)
    seq2 = sentetik.make_clip("N1", np.random.default_rng(5), p2)
    n1, n2 = preprocess.normalize(seq1), preprocess.normalize(seq2)
    assert np.nanmax(np.abs(n1["body"] - n2["body"])) < 0.05
    # kalça merkezi köken olmalı
    hip = (n1["body"][:, L_HIP] + n1["body"][:, R_HIP]) / 2
    assert np.nanmax(np.abs(hip)) < 1e-4


def test_el_eslestirme_bilege_yakinliga_gore():
    pose = np.full((33, 4), 0.5, np.float32)
    pose[15, :2] = [0.7, 0.5]   # sol bilek
    pose[16, :2] = [0.3, 0.5]   # sağ bilek
    h_near_left = np.full((21, 3), 0.7, np.float32); h_near_left[0, :2] = [0.69, 0.5]
    h_near_right = np.full((21, 3), 0.3, np.float32); h_near_right[0, :2] = [0.31, 0.5]
    left, right = assign_hands([h_near_right, h_near_left], pose)
    assert np.allclose(left[0, :2], [0.69, 0.5]) and np.allclose(right[0, :2], [0.31, 0.5])


# ---------------------------------------------------------------- özellikler
def _f(code, seed=3):
    rng = np.random.default_rng(seed)
    return features.extract_features(preprocess.normalize(sentetik.make_clip(code, rng, sentetik.make_person(rng))))


def test_31_ozellik_12_makro_19_mikro():
    f = _f("N1")
    g = features.feature_groups(f.keys())
    assert len(f) == 31 and len(g["makro"]) == 12 and len(g["mikro"]) == 19


def test_cebe_koyma_cep_bekleme_suresini_artirir():
    assert _f("S1")["mik_cep_bekleme_maks"] > _f("N1")["mik_cep_bekleme_maks"] + 1.0


def test_monta_saklama_govde_bekleme_suresini_artirir():
    assert _f("S4")["mik_govde_bekleme_maks"] > _f("N2")["mik_govde_bekleme_maks"] + 1.0


def test_bakinma_bas_donus_sayisini_artirir():
    assert _f("S3")["mik_bas_donus_sayisi"] > _f("N4")["mik_bas_donus_sayisi"]


def test_kadrajdan_cikis():
    assert _f("S2")["mak_kadrajdan_cikis"] > 0.5 and _f("N1")["mak_kadrajdan_cikis"] == 0.0


def test_erken_tahmin_kesmesi_kisa_klip_verir():
    rng = np.random.default_rng(0)
    n = preprocess.normalize(sentetik.make_clip("S1", rng))
    assert features.extract_features(n, upto=0.5)["mak_sure"] < features.extract_features(n)["mak_sure"]


# ---------------------------------------------------------------- değerlendirme
@pytest.fixture(scope="module")
def tablo(tmp_path_factory):
    d = tmp_path_factory.mktemp("npz")
    sentetik.write_dataset(d, n_persons=5, reps=2, seed=1)
    return dataset.build_feature_table(d), d


def test_tablo_boyutu(tablo):
    df, _ = tablo
    assert len(df) == 5 * 10 * 2 and df["kisi"].nunique() == 5


def test_loso_kisi_sizintisi_yok(tablo, monkeypatch):
    """Her turda test kişisi eğitim kümesinde OLMAMALI."""
    df, _ = tablo
    from sklearn.model_selection import LeaveOneGroupOut
    g = df["kisi"].values
    for tr, te in LeaveOneGroupOut().split(df, groups=g):
        assert set(g[tr]).isdisjoint(set(g[te]))


def test_modeller_karsilastirilir_ve_sansdan_iyi(tablo):
    df, _ = tablo
    cols = evaluate.feature_columns(df)
    models = {k: v for k, v in evaluate.make_models(cols=cols).items()
              if k in evaluate.ANA_MODELLER or k.startswith("Kural")}
    t, preds, cms = evaluate.compare_models_full(df, cols, models)
    assert len(t) == 5
    assert t["dengeli_dogruluk"].max() > 0.7          # sentetik veri ayrışabilir olmalı
    assert set(preds) == set(models)
    r = evaluate.mcnemar(preds["SVM (RBF)"], preds["Rastgele Orman"])
    assert 0.0 <= r["p_degeri"] <= 1.0


def test_kural_tabanli_esik_ogrenir():
    X = np.array([[0.0, 0.0], [0.1, 0.0], [2.0, 0.0], [0.0, 3.0]])
    y = np.array([0, 0, 1, 1])
    m = evaluate.KuralTabanli(feature_idx=(0, 1)).fit(X, y)
    assert (m.predict(X) == y).all()
    assert m.predict_proba(X).shape == (4, 2)


def test_ablasyon_ve_erken_tahmin(tablo):
    df, d = tablo
    m = evaluate.make_models()["Rastgele Orman"]
    ab = evaluate.ablation(df, m)
    assert list(ab["ozellik_grubu"]) == ["makro", "mikro", "makro+mikro"]
    part = {0.5: dataset.build_feature_table(d, upto=0.5)}
    ep = evaluate.early_prediction(df, part, m)
    assert len(ep) == 1 and 0 <= ep["f1"].iloc[0] <= 1


def test_ic_ice_ayar(tablo):
    df, _ = tablo
    cols = evaluate.feature_columns(df)
    m = {"KNN (ayarlı)": evaluate.make_tuned_models()["KNN (ayarlı)"]}
    t = evaluate.compare_models(df, cols, m)
    assert 0 <= t["f1"].iloc[0] <= 1


def test_yanlis_alarm_ve_hareket_tablosu(tablo):
    df, _ = tablo
    r = evaluate.evaluate(df, evaluate.feature_columns(df), evaluate.make_models()["Lojistik Regresyon"])
    h = evaluate.hareket_bazinda(r["tahminler"])
    assert set(h["hareket"]) == set(sentetik.HAREKETLER)
    ya = evaluate.zor_negatif_yanlis_alarm(r["tahminler"])
    assert 0 <= ya["yanlis_alarm_Z"] <= 1


def test_kayan_pencere():
    rng = np.random.default_rng(0)
    seq = sentetik.make_clip("S1", rng)
    d = sentetik.write_dataset  # noqa: F841  (yalnızca içe aktarma kontrolü)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        sentetik.write_dataset(tmp, n_persons=3, reps=1, seed=2)
        df = dataset.build_feature_table(tmp)
    cols = evaluate.feature_columns(df)
    m = evaluate.make_models()["Rastgele Orman"].fit(df[cols].values, df["etiket"].values)
    out = pipeline.predict_sliding(m, cols, seq, window_s=3, step_s=1)
    assert len(out) >= 2 and out["supheli_olasiligi"].between(0, 1).all()


def test_veri_ozeti(tablo):
    _, d = tablo
    kalite, sayim = pipeline.veri_ozeti(d)
    assert (sayim["TOPLAM"] == 20).all() and kalite["kisi_bulunma"].min() > 0.3
