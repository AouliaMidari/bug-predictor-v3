
import requests
import pandas as pd
import io
import json
import time

# ==========================================
# CONFIGURATION
# ==========================================

BASE_URL = "http://127.0.0.1:5000"

results = []

def test(name, condition, message=""):
    status = "PASS" if condition else "FAIL"

    results.append({
        "Test": name,
        "Statut": status,
        "Message": message
    })

    print(f"[{status}] {name} : {message}")


# ==========================================
# 1. TEST CONNEXION API
# ==========================================

print("\n========== TEST CONNEXION ==========\n")

try:
    response = requests.get(
        f"{BASE_URL}/health",
        timeout=10
    )

    test(
        "Connexion Flask",
        response.status_code == 200,
        f"HTTP {response.status_code}"
    )

except requests.RequestException as e:
    print("[ERREUR] Application Flask non accessible.")
    print("Lance d'abord : python app/app.py")
    raise SystemExit(1)


# ==========================================
# 2. TEST INFORMATIONS DU MODELE
# ==========================================

print("\n========== TEST MODELE ==========\n")

response = requests.get(f"{BASE_URL}/info")

test(
    "Endpoint /info",
    response.status_code == 200,
    "Informations du modèle accessibles"
)

if response.status_code != 200:
    raise SystemExit("Impossible de récupérer les features.")

info = response.json()

features = info.get("features", [])

test(
    "Chargement des features",
    len(features) > 0,
    f"{len(features)} variables détectées"
)

response = requests.get(f"{BASE_URL}/metrics")

test(
    "Endpoint /metrics",
    response.status_code == 200,
    "Métriques du modèle accessibles"
)


# ==========================================
# 3. TEST PREDICTION INDIVIDUELLE
# ==========================================

print("\n========== TEST PREDICTION ==========\n")

sample = {
    feature: 1 for feature in features
}

response = requests.post(
    f"{BASE_URL}/predict_one",
    json={"features": sample},
    timeout=20
)

test(
    "Prediction individuelle",
    response.status_code == 200,
    f"HTTP {response.status_code}"
)

if response.status_code == 200:

    prediction = response.json()

    print("Résultat :", json.dumps(
        prediction,
        indent=2,
        ensure_ascii=False
    ))

    test(
        "Résultat de prédiction",
        prediction.get("Prediction") in ["Bug", "Pas de bug"],
        str(prediction.get("Prediction"))
    )

    test(
        "Score de risque",
        0 <= prediction.get("Score_Risque", -1) <= 1,
        str(prediction.get("Score_Risque"))
    )


# ==========================================
# 4. TEST FICHIER CSV
# ==========================================

print("\n========== TEST CSV ==========\n")

df = pd.DataFrame([
    {feature: 1 for feature in features},
    {feature: 5 for feature in features},
    {feature: 10 for feature in features},
    {feature: 20 for feature in features},
])

csv_buffer = io.BytesIO(
    df.to_csv(index=False).encode("utf-8")
)

response = requests.post(
    f"{BASE_URL}/predict",
    files={
        "file": (
            "test.csv",
            csv_buffer,
            "text/csv"
        )
    },
    timeout=30
)

test(
    "Import CSV",
    response.status_code == 200,
    f"HTTP {response.status_code}"
)

if response.status_code == 200:

    data = response.json()

    test(
        "Nombre de lignes analysées",
        data.get("total_files") == 4,
        f"{data.get('total_files')} lignes"
    )

    print("Résumé :", data)


# ==========================================
# 5. TEST EXPORT CSV
# ==========================================

print("\n========== TEST EXPORT ==========\n")

csv_buffer = io.BytesIO(
    df.to_csv(index=False).encode("utf-8")
)

response = requests.post(
    f"{BASE_URL}/predict_csv",
    files={
        "file": (
            "test.csv",
            csv_buffer,
            "text/csv"
        )
    },
    timeout=30
)

test(
    "Export résultats CSV",
    response.status_code == 200
    and "text/csv" in response.headers.get("Content-Type", ""),
    f"HTTP {response.status_code}"
)


# ==========================================
# 6. TEST ANALYSE CODE PYTHON
# ==========================================

print("\n========== TEST CODE PYTHON ==========\n")

code = """
def calculer_total(prix, quantite):
    total = 0

    if prix > 0:
        for i in range(quantite):
            if i % 2 == 0:
                total += prix
            else:
                total += prix * 0.5

    return total


def verifier_stock(stock):
    if stock <= 0:
        return False

    return True
"""

response = requests.post(
    f"{BASE_URL}/predict_code",
    json={"code": code},
    timeout=30
)

test(
    "Analyse code Python",
    response.status_code == 200,
    f"HTTP {response.status_code}"
)

if response.status_code == 200:

    data = response.json()

    test(
        "Détection des fonctions",
        len(data.get("results", [])) > 0,
        f"{len(data.get('results', []))} fonctions"
    )

    print("Résultats :", data)


# ==========================================
# 7. TEST FICHIER INVALIDE
# ==========================================

print("\n========== TEST SECURITE ==========\n")

response = requests.post(
    f"{BASE_URL}/predict",
    files={
        "file": (
            "document.txt",
            b"contenu incorrect",
            "text/plain"
        )
    }
)

test(
    "Rejet fichier incorrect",
    response.status_code == 400,
    f"HTTP {response.status_code}"
)


# ==========================================
# 8. TEST JSON INVALIDE
# ==========================================

response = requests.post(
    f"{BASE_URL}/predict_one",
    json={"wrong": "data"}
)

test(
    "Rejet JSON invalide",
    response.status_code == 400,
    f"HTTP {response.status_code}"
)


# ==========================================
# 9. RAPPORT FINAL
# ==========================================

print("\n========== RAPPORT FINAL ==========\n")

report = pd.DataFrame(results)

print(report.to_string(index=False))

passed = sum(
    item["Statut"] == "PASS"
    for item in results
)

failed = sum(
    item["Statut"] == "FAIL"
    for item in results
)

total = len(results)

print("\n===================================")
print(f"TOTAL TESTS : {total}")
print(f"PASS        : {passed}")
print(f"FAIL        : {failed}")
print(f"REUSSITE    : {passed / total * 100:.2f}%")
print("===================================")

report.to_csv(
    "rapport_tests_bug_predictor.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\nRapport sauvegardé : rapport_tests_bug_predictor.csv")
