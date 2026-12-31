"""Gruplu model değerlendirmesi (her turda bir grup tamamen testte).

Grup = kişi olduğunda (özgün veri) bu, kişiden bağımsız LOSO doğrulamasıdır. MNNIT setinde
kişi bilgisi olmadığından gruplar sınıf dengeli 5 rastgele sahte gruptur (gruplu 5-kat);
o durumda sonuç "kişiden bağımsız" değil, "klipten bağımsız"dır.

Neden gruplu (kişiden bağımsız) değerlendirme?
    Aynı kişinin klipleri hem eğitimde hem testte olursa model hareketi değil
    KİŞİYİ (boyunu, yürüyüşünü) tanıyarak yüksek başarı gösterebilir. Bu yanıltıcıdır.
    Leave-One-Subject-Out (LOSO) doğrulamasında her turda bir kişi tamamen
    dışarıda bırakılır ve model o kişiyi hiç görmeden test edilir. Raporlanan
    başarı, "sistem yeni bir müşteride nasıl çalışır?" sorusunun dürüst cevabıdır.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import binom
import sklearn
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import (HistGradientBoostingClassifier, RandomForestClassifier,
                              VotingClassifier)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GridSearchCV, GroupKFold, LeaveOneGroupOut
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from .features import feature_groups

_SK = tuple(int(x) for x in sklearn.__version__.split(".")[:2] if x.isdigit())


def _svc(seed: int = 42, **kw):
    """Olasılık verebilen SVM. scikit-learn 1.9+ 'probability=True'yı kaldırdığı için
    sürüme göre kalibrasyonlu sarmalayıcı kullanılır (Colab'daki sürüm farklı olabilir)."""
    if _SK >= (1, 9):
        return CalibratedClassifierCV(SVC(random_state=seed, **kw), ensemble=False)
    return SVC(probability=True, random_state=seed, **kw)


def _svc_prefix() -> str:
    return "calibratedclassifiercv__estimator__" if _SK >= (1, 9) else "svc__"


META_COLS = ["dosya", "kisi", "hareket", "tekrar", "kamera", "etiket"]


def feature_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c.startswith(("mak_", "mik_"))]


class KuralTabanli(BaseEstimator, ClassifierMixin):
    """Makine öğrenmesi OLMAYAN karşılaştırma yöntemi (taban çizgisi).

    Kural: "bir bilek cepte veya gövdenin önünde EŞİK saniyeden uzun kaldıysa şüpheli".
    Eşik, eğitim kişilerinden dengeli doğruluğu en yüksek yapan değer olarak seçilir.
    Bu yöntemin amacı şu soruyu cevaplamaktır: "Basit bir kural yetmez miydi,
    neden makine öğrenmesi?" ML modelleri bu kuraldan iyi değilse, ML gereksizdir.

    feature_idx: kuralın kullandığı sütunların (ölçeklenmemiş) indeksleri.
    """

    def __init__(self, feature_idx=(0,)):
        self.feature_idx = feature_idx

    def _s(self, X):
        X = np.asarray(X, dtype=float)
        return np.nanmax(X[:, list(self.feature_idx)], axis=1)

    def fit(self, X, y):
        y = np.asarray(y)
        self.classes_ = np.array([0, 1])
        s = self._s(X)
        cands = np.unique(np.concatenate([s, [s.min() - 1e-6]]))
        best, best_thr = -1.0, float(cands[0])
        for thr in cands:
            b = balanced_accuracy_score(y, (s > thr).astype(int))
            if b > best:
                best, best_thr = b, float(thr)
        self.esik_ = best_thr
        self.olcek_ = float(np.std(s)) or 1.0
        return self

    def predict(self, X):
        return (self._s(X) > self.esik_).astype(int)

    def predict_proba(self, X):
        p1 = 1.0 / (1.0 + np.exp(-(self._s(X) - self.esik_) / self.olcek_))
        return np.column_stack([1 - p1, p1])


RULE_FEATURES = ("mik_cep_bekleme_maks", "mik_govde_bekleme_maks")


def make_models(seed: int = 42, cols: list[str] | None = None) -> dict:
    """Derste işlenen modeller. Hepsi aynı ön işlemden geçer: eksik değer doldurma + ölçekleme.

    cols verilirse ve kuralın sütunları içindeyse, ML olmayan "Kural tabanlı" taban çizgisi de eklenir.
    """
    def pipe(clf):
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), clf)

    models = {
        "Lojistik Regresyon": pipe(LogisticRegression(max_iter=2000)),
        "KNN (k=5)": pipe(KNeighborsClassifier(n_neighbors=5)),
        "Karar Ağacı": pipe(DecisionTreeClassifier(max_depth=5, random_state=seed)),
        "SVM (RBF)": pipe(_svc(seed, kernel="rbf", gamma="scale")),
        "Rastgele Orman": pipe(RandomForestClassifier(n_estimators=300, random_state=seed)),
        "Gradyan Artırma": pipe(HistGradientBoostingClassifier(random_state=seed)),
        "Topluluk (oylama)": pipe(VotingClassifier(voting="soft", estimators=[
            ("lr", LogisticRegression(max_iter=2000)),
            ("svm", _svc(seed)),
            ("rf", RandomForestClassifier(n_estimators=300, random_state=seed)),
        ])),
    }
    if cols is not None and all(c in cols for c in RULE_FEATURES):
        idx = tuple(cols.index(c) for c in RULE_FEATURES)
        models["Kural tabanlı (ML değil)"] = make_pipeline(SimpleImputer(strategy="median"),
                                                           KuralTabanli(feature_idx=idx))
    return models


ANA_MODELLER = ["Lojistik Regresyon", "KNN (k=5)", "SVM (RBF)", "Rastgele Orman"]


def make_tuned_models(seed: int = 42, inner_splits: int = 3) -> dict:
    """Hiperparametresi İÇ çapraz doğrulamayla seçilen 4 ana model (iç içe / nested LOSO).

    Dış döngü: LOSO (test kişisi hiç görülmez). İç döngü: kalan kişiler arasında
    GroupKFold ile ızgara araması. Böylece hiperparametre seçimi de test kişisine bakmadan yapılır.
    """
    def pipe(clf):
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), clf)

    def gs(clf, grid):
        pre = _svc_prefix() if isinstance(clf, (SVC, CalibratedClassifierCV)) else f"{type(clf).__name__.lower()}__"
        return GridSearchCV(pipe(clf), {f"{pre}{k}": v for k, v in grid.items()},
                            cv=GroupKFold(n_splits=inner_splits), scoring="balanced_accuracy", n_jobs=-1)

    return {
        "Lojistik Regresyon (ayarlı)": gs(LogisticRegression(max_iter=2000), {"C": [0.01, 0.1, 1, 10]}),
        "KNN (ayarlı)": gs(KNeighborsClassifier(), {"n_neighbors": [3, 5, 9, 15], "weights": ["uniform", "distance"]}),
        "SVM (ayarlı)": gs(_svc(seed),
                           {"C": [0.1, 1, 10, 100], "gamma": ["scale", 0.01, 0.1]}),
        "Rastgele Orman (ayarlı)": gs(RandomForestClassifier(random_state=seed),
                                      {"n_estimators": [300], "max_depth": [None, 5, 10],
                                       "min_samples_leaf": [1, 3]}),
    }


def _fit(model, X, y, groups):
    """GridSearchCV ise iç döngüye kişi bilgisini de verir (iç bölmede de kişi karışmasın)."""
    if isinstance(model, GridSearchCV):
        n = len(np.unique(groups))
        if n < 2:
            raise ValueError("İç doğrulama için eğitimde en az 2 kişi gerekir.")
        model.set_params(cv=GroupKFold(n_splits=min(model.cv.n_splits, n)))
        return model.fit(X, y, groups=groups)
    return model.fit(X, y)


def _score(model, X):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    return model.decision_function(X)


def _metrics(y, pred, score) -> dict:
    out = {
        "dogruluk": accuracy_score(y, pred),
        "dengeli_dogruluk": balanced_accuracy_score(y, pred),
        "f1": f1_score(y, pred, zero_division=0),
        "kesinlik": precision_score(y, pred, zero_division=0),
        "duyarlilik": recall_score(y, pred, zero_division=0),
    }
    out["roc_auc"] = roc_auc_score(y, score) if len(np.unique(y)) == 2 else np.nan
    return out


def loso_predict(df: pd.DataFrame, cols: list[str], model) -> pd.DataFrame:
    """Her klip için, o klibin kişisi eğitimde yokken yapılan tahmini döndürür."""
    groups = df["kisi"].values
    if len(np.unique(groups)) < 2:
        raise ValueError("Gruplu test için en az 2 farklı grup (kişi) gerekir.")
    X, y = df[cols].values.astype(float), df["etiket"].values
    pred = np.zeros(len(df), dtype=int)
    score = np.zeros(len(df), dtype=float)
    for tr, te in LeaveOneGroupOut().split(X, y, groups):
        m = clone(model)
        if len(np.unique(y[tr])) < 2:             # eğitimde tek sınıf kaldıysa
            pred[te], score[te] = y[tr][0], float(y[tr][0])
            continue
        _fit(m, X[tr], y[tr], groups[tr])
        pred[te], score[te] = m.predict(X[te]), _score(m, X[te])
    return df[[c for c in META_COLS if c in df]].assign(tahmin=pred, skor=score)


def evaluate(df: pd.DataFrame, cols: list[str], model) -> dict:
    """LOSO metrikleri + karmaşıklık matrisi + kişi bazında doğruluk."""
    p = loso_predict(df, cols, model)
    res = _metrics(p["etiket"], p["tahmin"], p["skor"])
    per = p.groupby("kisi").apply(lambda g: accuracy_score(g["etiket"], g["tahmin"]), include_groups=False)
    res["kisi_dogruluk_std"] = float(per.std(ddof=0))
    res["karmasiklik"] = confusion_matrix(p["etiket"], p["tahmin"], labels=[0, 1])
    res["tahminler"] = p
    return res


def compare_models(df: pd.DataFrame, cols: list[str] | None = None, models: dict | None = None) -> pd.DataFrame:
    """Tüm modelleri aynı LOSO düzeniyle karşılaştırır."""
    cols = cols or feature_columns(df)
    models = models or make_models(cols=cols)
    rows = []
    for name, m in models.items():
        r = evaluate(df, cols, m)
        rows.append({"model": name, **{k: v for k, v in r.items() if k not in ("karmasiklik", "tahminler")}})
    return pd.DataFrame(rows).sort_values("f1", ascending=False).reset_index(drop=True)


def ablation(df: pd.DataFrame, model) -> pd.DataFrame:
    """Sadece makro / sadece mikro / ikisi birlikte. Projenin ana iddiasını test eder."""
    rows = []
    for name, cols in feature_groups(feature_columns(df)).items():
        r = evaluate(df, cols, model)
        rows.append({"ozellik_grubu": name, "ozellik_sayisi": len(cols),
                     **{k: v for k, v in r.items() if k not in ("karmasiklik", "tahminler")}})
    return pd.DataFrame(rows)


def early_prediction(full: pd.DataFrame, partial: dict[float, pd.DataFrame], model,
                     cols: list[str] | None = None) -> pd.DataFrame:
    """Erken tahmin eğrisi.

    Model TAM kliplerle eğitilir; test kişisinin klipleri ise yalnızca ilk
    %X'i görülmüş halde verilir. "Şüpheli hareket bitmeden fark edilebiliyor mu?"
    sorusunu cevaplar.

    partial: {oran: o orana kadar kesilmiş kliplerden üretilmiş özellik tablosu}
    """
    cols = cols or feature_columns(full)
    groups = full["kisi"].values
    X, y = full[cols].values.astype(float), full["etiket"].values
    rows = []
    for frac, dfp in sorted(partial.items()):
        dfp = dfp.set_index("dosya").loc[full["dosya"]].reset_index()   # aynı sıra
        Xp = dfp[cols].values.astype(float)
        pred = np.zeros(len(full), int); score = np.zeros(len(full))
        for tr, te in LeaveOneGroupOut().split(X, y, groups):
            if len(np.unique(y[tr])) < 2:
                pred[te], score[te] = y[tr][0], float(y[tr][0])
                continue
            m = _fit(clone(model), X[tr], y[tr], groups[tr])
            pred[te], score[te] = m.predict(Xp[te]), _score(m, Xp[te])
        rows.append({"gorulen_oran": frac, **_metrics(y, pred, score)})
    return pd.DataFrame(rows)


def feature_importance(df: pd.DataFrame, cols: list[str] | None = None, seed: int = 42) -> pd.DataFrame:
    """Rastgele Orman özellik önemleri (tüm veriyle; betimsel amaçlı, başarı ölçüsü değildir)."""
    cols = cols or feature_columns(df)
    m = make_pipeline(SimpleImputer(strategy="median"),
                      RandomForestClassifier(n_estimators=500, random_state=seed))
    m.fit(df[cols].values.astype(float), df["etiket"].values)
    imp = m[-1].feature_importances_
    out = pd.DataFrame({"ozellik": cols, "onem": imp})
    out["grup"] = np.where(out["ozellik"].str.startswith("mak_"), "makro", "mikro")
    return out.sort_values("onem", ascending=False).reset_index(drop=True)


def hareket_bazinda(tahminler: pd.DataFrame) -> pd.DataFrame:
    """Hareket kodu (N1..S4, Z1..) bazında: kaç klip, kaçı 'şüpheli' dendi.

    Z (zor negatif) satırları YANLIŞ ALARM oranını gösterir: kendi telefonunu cebine koyan
    masum müşteriye kaç kez alarm verildi? Mağaza için bu sayı en az doğruluk kadar önemlidir.
    """
    g = tahminler.groupby("hareket")
    out = pd.DataFrame({
        "klip": g.size(),
        "gercek_etiket": g["etiket"].first(),
        "supheli_denen": g["tahmin"].sum(),
    })
    out["supheli_denme_orani"] = out["supheli_denen"] / out["klip"]
    out["dogru_orani"] = g.apply(lambda d: float((d["tahmin"] == d["etiket"]).mean()), include_groups=False)
    return out.reset_index()


def zor_negatif_yanlis_alarm(tahminler: pd.DataFrame) -> dict:
    """Normal (N) ve zor negatif (Z) kliplerde ayrı ayrı yanlış alarm oranı."""
    out = {}
    for k in ("N", "Z"):
        d = tahminler[tahminler["hareket"].str.upper().str.startswith(k)]
        out[f"yanlis_alarm_{k}"] = float(d["tahmin"].mean()) if len(d) else float("nan")
    return out


def kisi_bazinda(tahminler: pd.DataFrame) -> pd.DataFrame:
    """Her test kişisi için doğruluk (LOSO'da her kişi bir 'kat'tır)."""
    g = tahminler.groupby("kisi")
    return pd.DataFrame({
        "klip": g.size(),
        "dogruluk": g.apply(lambda d: accuracy_score(d["etiket"], d["tahmin"]), include_groups=False),
        "dengeli_dogruluk": g.apply(lambda d: balanced_accuracy_score(d["etiket"], d["tahmin"])
                                    if d["etiket"].nunique() == 2 else np.nan, include_groups=False),
    }).reset_index()


def mcnemar(tahmin_a: pd.DataFrame, tahmin_b: pd.DataFrame) -> dict:
    """İki modelin AYNI kliplerdeki tahminlerini McNemar kesin (binom) testiyle karşılaştırır.

    b = A doğru, B yanlış;  c = A yanlış, B doğru.  H0: iki modelin hata oranı aynı.
    p < 0.05 ise fark "tesadüf değil" denebilir. Küçük veride p genelde büyük çıkar;
    bu durumda "fark var" DEMEMEK gerekir.
    """
    a = tahmin_a.set_index("dosya"); b_ = tahmin_b.set_index("dosya").loc[a.index]
    ok_a = (a["tahmin"] == a["etiket"]).values
    ok_b = (b_["tahmin"] == b_["etiket"]).values
    b = int(np.sum(ok_a & ~ok_b)); c = int(np.sum(~ok_a & ok_b))
    n = b + c
    p = 1.0 if n == 0 else float(min(1.0, 2 * binom.cdf(min(b, c), n, 0.5)))
    return {"A_dogru_B_yanlis": b, "A_yanlis_B_dogru": c, "p_degeri": p}


def compare_models_full(df: pd.DataFrame, cols: list[str] | None = None, models: dict | None = None):
    """compare_models gibi, ama tahminleri de döndürür (McNemar ve hata analizi için).

    Dönen: (özet tablo, {model adı: tahmin tablosu}, {model adı: karmaşıklık matrisi})
    """
    cols = cols or feature_columns(df)
    models = models or make_models(cols=cols)
    rows, preds, cms = [], {}, {}
    for name, m in models.items():
        r = evaluate(df, cols, m)
        preds[name], cms[name] = r["tahminler"], r["karmasiklik"]
        rows.append({"model": name, **zor_negatif_yanlis_alarm(r["tahminler"]),
                     **{k: v for k, v in r.items() if k not in ("karmasiklik", "tahminler")}})
    tablo = pd.DataFrame(rows).sort_values("f1", ascending=False).reset_index(drop=True)
    return tablo, preds, cms
