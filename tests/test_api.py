import io
import zipfile

import pytest
from conftest import FEATURES


def post_csv(client, content, name="data.csv", url="/predict"):
    return client.post(url, data={"file": (io.BytesIO(content), name)}, content_type="multipart/form-data")


# ---------- endpoints simples ----------
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_info_and_metrics(client):
    assert client.get("/info").get_json()["features"] == FEATURES
    assert client.get("/metrics").status_code == 200


def test_template_has_all_columns(client):
    header = client.get("/template").data.decode().splitlines()[0]
    assert all(f in header for f in FEATURES)


def test_home_page_and_security_headers(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert "Content-Security-Policy" in r.headers


def test_unknown_route_is_json_404(client):
    r = client.get("/nope")
    assert r.status_code == 404 and "error" in r.get_json()


# ---------- /predict (CSV) ----------
def test_predict_csv_ok(client, valid_csv):
    r = post_csv(client, valid_csv)
    data = r.get_json()
    assert r.status_code == 200
    assert data["total_files"] == 10
    scores = [row["Score_Risque"] for row in data["results"]]
    assert scores == sorted(scores, reverse=True)  # trié par risque décroissant
    assert all(0 <= s <= 1 for s in scores)
    assert sum(data["repartition_risque"].values()) == 10


def test_predict_csv_semicolon_separator(client, valid_csv):
    content = valid_csv.decode().replace(",", ";").encode()
    assert post_csv(client, content).status_code == 200


def test_predict_csv_export(client, valid_csv):
    r = post_csv(client, valid_csv, url="/predict_csv")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert "Score_Risque" in r.data.decode().splitlines()[0]


@pytest.mark.parametrize(
    "content,fragment",
    [
        (b"", "vide"),
        (b"a,b\n1,2\n", "Colonnes manquantes"),
    ],
)
def test_predict_csv_bad_input(client, content, fragment):
    r = post_csv(client, content)
    assert r.status_code == 400 and fragment in r.get_json()["error"]


def test_predict_csv_negative_value(client, synthetic_data):
    X, _ = synthetic_data
    bad = X.head(3).copy()
    bad.loc[0, "loc"] = -5
    r = post_csv(client, bad.to_csv(index=False).encode())
    assert r.status_code == 400 and "positives" in r.get_json()["error"]


def test_predict_csv_non_numeric(client, synthetic_data):
    X, _ = synthetic_data
    bad = X.head(3).astype(object).copy()
    bad.loc[1, "v"] = "abc"
    r = post_csv(client, bad.to_csv(index=False).encode())
    assert r.status_code == 400


def test_predict_csv_wrong_extension(client, valid_csv):
    assert post_csv(client, valid_csv, name="data.txt").status_code == 400


def test_predict_without_file(client):
    assert client.post("/predict").status_code == 400


def test_request_too_large(client, appmod):
    big = b"x" * (appmod.MAX_REQUEST_BYTES + 1024)
    assert post_csv(client, big).status_code == 413


# ---------- /predict_one ----------
def test_predict_one_ok_and_consistent_with_csv(client, synthetic_data):
    X, _ = synthetic_data
    row = {f: float(X.iloc[0][f]) for f in FEATURES}
    one = client.post("/predict_one", json={"features": row}).get_json()
    csv = post_csv(client, X.head(1).to_csv(index=False).encode()).get_json()["results"][0]
    assert one["Score_Risque"] == csv["Score_Risque"]
    assert one["Prediction"] == csv["Prediction"]


def test_predict_one_missing_feature(client):
    r = client.post("/predict_one", json={"features": {"loc": 10}})
    assert r.status_code == 400


def test_predict_one_bad_json(client):
    assert client.post("/predict_one", data="pas du json").status_code == 400


# ---------- /predict_code ----------
CODE = """
def simple(a, b):
    return a + b

def branchy(x):
    total = 0
    for i in range(x):
        if i % 2 == 0:
            total += i
        elif i % 3 == 0:
            total -= i
        else:
            while total > 100:
                total //= 2
    return total

class Calculator:
    def add(self, a, b):
        return a + b

    def divide(self, a, b):
        if b == 0:
            raise ValueError("zero")
        return a / b
"""


def test_predict_code_detects_functions_and_methods(client):
    r = client.post("/predict_code", json={"code": CODE})
    data = r.get_json()
    assert r.status_code == 200
    names = {row["Fonction"] for row in data["results"]}
    assert {"simple", "branchy", "Calculator.add", "Calculator.divide"} <= names
    assert "avertissement" in data


def test_predict_code_class_only(client):
    code = "class A:\n    def f(self, x):\n        return x * 2\n"
    r = client.post("/predict_code", json={"code": code})
    assert r.status_code == 200 and r.get_json()["results"][0]["Fonction"] == "A.f"


def test_predict_code_nested_function(client):
    code = "def outer(x):\n    def inner(y):\n        return y + 1\n    return inner(x)\n"
    names = {r["Fonction"] for r in client.post("/predict_code", json={"code": code}).get_json()["results"]}
    assert "outer" in names and any("inner" in n for n in names)


@pytest.mark.parametrize(
    "code,status",
    [
        ("def broken(:\n  pass", 400),
        ("x = 1", 400),
        ("", 400),
    ],
)
def test_predict_code_errors(client, code, status):
    assert client.post("/predict_code", json={"code": code}).status_code == status


def test_predict_code_too_long(client, appmod):
    code = "x = 1\n" * (appmod.MAX_CODE_CHARS // 6 + 10)
    assert client.post("/predict_code", json={"code": code}).status_code == 400


# ---------- /predict_files (py + zip) ----------
def make_zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in entries.items():
            z.writestr(name, content)
    return buf.getvalue()


def post_files(client, files):
    return client.post(
        "/predict_files", data={"files": [(io.BytesIO(c), n) for n, c in files]}, content_type="multipart/form-data"
    )


def test_predict_files_py(client):
    r = post_files(client, [("mod.py", CODE.encode())])
    data = r.get_json()
    assert r.status_code == 200 and data["fichiers_analyses"] == 1
    assert data["total_fonctions"] >= 4


def test_predict_files_zip_skips_venv(client):
    z = make_zip({"proj/a.py": CODE, "proj/venv/lib/b.py": CODE})
    data = post_files(client, [("proj.zip", z)]).get_json()
    assert data["fichiers_analyses"] == 1


def test_zip_path_traversal_rejected(client):
    z = make_zip({"../evil.py": "def f():\n    return 1\n"})
    r = post_files(client, [("evil.zip", z)])
    assert r.status_code == 400 and "dangereux" in r.get_json()["error"]


def test_zip_bomb_rejected(client):
    z = make_zip({"bomb.py": "#" + "A" * 900_000})
    r = post_files(client, [("bomb.zip", z)])
    assert r.status_code == 400


def test_unsupported_format(client):
    assert post_files(client, [("data.exe", b"MZ")]).status_code == 400


def test_invalid_zip(client):
    assert post_files(client, [("x.zip", b"pas un zip")]).status_code == 400


def test_function_limit_is_enforced(client, appmod):
    n = appmod.MAX_FUNCTIONS + 5
    code = "\n".join(f"def f{i}():\n    return {i}\n" for i in range(n))
    r = post_files(client, [("big.py", code.encode())])
    assert r.status_code == 400
