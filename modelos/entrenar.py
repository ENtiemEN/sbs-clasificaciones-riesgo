"""Modelos y validación con ventana creciente (expanding window)."""
from __future__ import annotations

import itertools

import numpy as np
import torch
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from xgboost import XGBClassifier

from .panel import HORIZONTE

SEMILLA = 2026
PRIMER_TEST = 10          # índice de 2017-03
ORIGENES_AJUSTE = range(5, PRIMER_TEST - HORIZONTE + 1)  # sus etiquetas ya se conocían en 2017-03
torch.set_num_threads(8)

REJILLA = {
    "logistica": dict(C=[0.003, 0.03, 0.3], peso=[0.5, 1.0]),
    "random_forest": dict(hoja=[3, 10, 25], peso=[0.5, 1.0]),
    "xgboost": dict(prof=[2, 4], arboles=[100, 300], peso=[0.5, 1.0]),
    "mlp": dict(oculta=[16, 64], l2=[1e-3, 1e-1], peso=[0.5, 1.0]),
    "gru": dict(oculta=[16, 32], l2=[1e-3, 1e-1], peso=[0.5, 1.0]),
}
NOMBRES = {"persistencia": "Persistencia (línea base)", "transicion": "Matriz de transición",
           "logistica": "Regresión logística", "random_forest": "Random Forest", "xgboost": "XGBoost",
           "mlp": "MLP", "gru": "GRU"}


class Prepara:
    """Recorte de extremos (1-99 %), mediana, marca de faltante y escala: todo se aprende en entrenamiento."""

    def fit(self, X):
        self.lo, self.hi = np.nanpercentile(X, 1, axis=0), np.nanpercentile(X, 99, axis=0)
        self.med = np.nanmedian(X, axis=0)
        for a in (self.lo, self.hi, self.med):
            a[np.isnan(a)] = 0.0
        self.falta = np.isnan(X).mean(axis=0) > 0.01
        Z = self._limpia(X)
        self.mu, self.sd = Z.mean(0), Z.std(0)
        self.sd[self.sd < 1e-9] = 1.0
        return self

    def _limpia(self, X):
        return np.where(np.isnan(X), self.med, np.clip(X, self.lo, self.hi))

    def transform(self, X):
        return np.hstack([(self._limpia(X) - self.mu) / self.sd, np.isnan(X)[:, self.falta].astype(float)])


def pesos(y, k, exponente):
    n = np.bincount(y, minlength=k).astype(float)
    w = np.where(n > 0, (len(y) / (k * np.maximum(n, 1))) ** exponente, 1.0)
    return w


class _Red(torch.nn.Module):
    def __init__(self, d, k, oculta, canales=0):
        super().__init__()
        self.gru = torch.nn.GRU(canales, oculta, batch_first=True) if canales else None
        self.cab = torch.nn.Sequential(torch.nn.Linear(d + (oculta if canales else 0), oculta), torch.nn.ReLU(),
                                       torch.nn.Dropout(0.3), torch.nn.Linear(oculta, k))

    def forward(self, x, s=None):
        if self.gru is not None:
            x = torch.cat([x, self.gru(s)[1][-1]], 1)
        return self.cab(x)


def _entrena_red(X, S, y, k, w, oculta, l2, epocas=120, semillas=5):
    X, y = torch.tensor(X, dtype=torch.float32), torch.tensor(y)
    S = None if S is None else torch.tensor(S, dtype=torch.float32)
    perdida = torch.nn.CrossEntropyLoss(weight=torch.tensor(w, dtype=torch.float32))
    redes = []
    for s in range(semillas):
        torch.manual_seed(SEMILLA + s)
        red = _Red(X.shape[1], k, oculta, 0 if S is None else S.shape[2])
        opt = torch.optim.AdamW(red.parameters(), lr=3e-3, weight_decay=l2)
        for _ in range(epocas):
            for lote in torch.randperm(len(X)).split(256):
                opt.zero_grad()
                perdida(red(X[lote], None if S is None else S[lote]), y[lote]).backward()
                opt.step()
        redes.append(red.eval())
    return redes


class Modelo:
    """Interfaz común. `proba` devuelve la salida ponderada; `corrige` deshace los pesos de clase."""

    def __init__(self, nombre, k, cols, cols_est, **hp):
        self.nombre, self.k, self.hp = nombre, k, hp
        self.cols, self.cols_est = cols, cols_est  # la GRU recibe los ratios como secuencia, no como resumen

    def _xs(self, X, S, ajusta=False):
        if self.nombre != "gru":
            if ajusta:
                self.prep = Prepara().fit(X)
            return self.prep.transform(X), None
        X = X[:, self.cols_est]
        n, t, c = S.shape
        if ajusta:
            self.prep, self.prep_s = Prepara().fit(X), Prepara().fit(S.reshape(-1, c))
        return self.prep.transform(X), self.prep_s.transform(S.reshape(-1, c)).reshape(n, t, -1)

    def fit(self, X, S, y):
        hp, k = self.hp, self.k
        Xp, Sp = self._xs(X, S, True)
        self.w = pesos(y, k, hp["peso"])
        sw = self.w[y]
        self.clases = np.unique(y)
        yc = np.searchsorted(self.clases, y)
        if self.nombre == "logistica":
            self.m = LogisticRegression(C=hp["C"], max_iter=3000).fit(Xp, yc, sample_weight=sw)
        elif self.nombre == "random_forest":
            self.m = RandomForestClassifier(400, min_samples_leaf=hp["hoja"], max_features="sqrt", n_jobs=8,
                                            random_state=SEMILLA).fit(Xp, yc, sample_weight=sw)
        elif self.nombre == "xgboost":
            self.m = XGBClassifier(n_estimators=hp["arboles"], max_depth=hp["prof"], learning_rate=0.05, subsample=0.8,
                                   colsample_bytree=0.5, min_child_weight=3, reg_lambda=5, n_jobs=8, tree_method="hist",
                                   random_state=SEMILLA).fit(Xp, yc, sample_weight=sw)
        else:
            self.m = _entrena_red(Xp, Sp, yc, len(self.clases), self.w[self.clases], hp["oculta"], hp["l2"])
        return self

    def proba(self, X, S):
        Xp, Sp = self._xs(X, S)
        if isinstance(self.m, list):
            with torch.no_grad():
                a = torch.tensor(Xp, dtype=torch.float32)
                b = None if Sp is None else torch.tensor(Sp, dtype=torch.float32)
                q = np.mean([torch.softmax(r(a, b), 1).numpy() for r in self.m], axis=0)
        else:
            q = self.m.predict_proba(Xp)
        P = np.zeros((len(X), self.k))
        P[:, self.clases] = q
        return P

    def corrige(self, P):
        Q = P / self.w
        return Q / Q.sum(1, keepdims=True)


def cortes(i: np.ndarray, t: int, con: np.ndarray):
    """Entrenamiento: etiquetas ya observadas en t (origen + HORIZONTE <= t). Prueba: origen t."""
    return np.flatnonzero((i + HORIZONTE <= t) & con), np.flatnonzero((i == t) & con)


def combinaciones(nombre):
    r = REJILLA[nombre]
    return [dict(zip(r, v)) for v in itertools.product(*r.values())]


def ajustar(nombre, X, S, y, i, k, args):
    """Elige hiperparámetros por macro-F1 con cortes anteriores al primer test; luego quedan fijos."""
    con, mejor = y >= 0, None
    for hp in combinaciones(nombre):
        real, pred = [], []
        for t in ORIGENES_AJUSTE:
            a, b = cortes(i, t, con)
            m = Modelo(nombre, k, *args, **hp).fit(X[a], S[a], y[a])
            pred.append(m.proba(X[b], S[b]).argmax(1)); real.append(y[b])
        f = f1_score(np.concatenate(real), np.concatenate(pred), average="macro", labels=range(k), zero_division=0)
        if mejor is None or f > mejor[0]:
            mejor = (f, hp)
    return mejor[1], float(mejor[0])


def validar(nombre, X, S, y, i, k, args, hp, baraja=False, guardar=False):
    """Un modelo nuevo por corte. Devuelve índices de prueba, probabilidades ponderadas y corregidas."""
    con, rng = y >= 0, np.random.default_rng(SEMILLA)
    idx, P, Q, modelos = [], [], [], []
    for t in range(PRIMER_TEST, i[con].max() + 1):
        a, b = cortes(i, t, con)
        ya = rng.permutation(y[a]) if baraja else y[a]
        m = Modelo(nombre, k, *args, **hp).fit(X[a], S[a], ya)
        p = m.proba(X[b], S[b])
        idx.append(b); P.append(p); Q.append(m.corrige(p))
        if guardar:
            modelos.append((b, m))
    return np.concatenate(idx), np.vstack(P), np.vstack(Q), modelos


def base(nombre, y, i, actual, k):
    """Líneas base: repetir el estado actual, o la frecuencia histórica de cada transición por letra."""
    con = y >= 0
    idx, P = [], []
    for t in range(PRIMER_TEST, i[con].max() + 1):
        a, b = cortes(i, t, con)
        if nombre == "persistencia":
            p = np.eye(k)[actual[b] if k == 4 else np.ones(len(b), int)]
        else:
            T = np.ones((4, k)) * 0.5
            np.add.at(T, (actual[a], y[a]), 1)
            p = (T / T.sum(1, keepdims=True))[actual[b]]
        idx.append(b); P.append(p)
    return np.concatenate(idx), np.vstack(P)
