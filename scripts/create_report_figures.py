"""Graphiques issus des métriques enregistrées, sans réévaluer le test."""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
result = json.loads((ROOT / "reports/experimentation_01/results.json").read_text(encoding="utf-8"))
output = ROOT / "reports/figures"
output.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

labels = ["Logistique\nC = 0,1", "Logistique\nC = 1", "Forêt\nprofondeur 12", "Forêt\nsans limite"]
recall = [100 * candidate["validation"]["recall"] for candidate in result["candidates"]]
fpr = [100 * candidate["validation"]["false_positive_rate"] for candidate in result["candidates"]]
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
for ax, values, title, limit in [(axes[0], recall, "Attaques détectées sur validation (%)", 110), (axes[1], fpr, "Fausses alertes sur validation (%)", 1.25)]:
    bars = ax.bar(labels, values, color=["#45647b", "#45647b", "#168577", "#168577"], width=0.6)
    ax.bar_label(bars, labels=[f"{value:.2f}" for value in values], padding=5)
    ax.set_ylim(0, limit)
    ax.set_title(title, fontsize=12, pad=16)
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.2)
axes[1].axhline(1, color="#b44545", linestyle="--", label="Limite expérimentale : 1 %")
axes[1].legend(loc="upper left", fontsize=9)
fig.suptitle("Comparaison des quatre configurations avant le test final", fontsize=14)
fig.savefig(output / "01_comparaison_validation.png", dpi=200)
plt.close(fig)

matrix = np.array(result["test"]["confusion_matrix"])
fig, ax = plt.subplots(figsize=(7, 5.4), layout="constrained")
ax.imshow(matrix, cmap="Blues", vmin=0, vmax=matrix.max())
for (row, column), value in np.ndenumerate(matrix):
    text = [["Normaux reconnus", "Fausses alertes"], ["Attaques manquées", "Attaques détectées"]][row][column]
    ax.text(column, row, f"{value:,}\n{text}".replace(",", " "), ha="center", va="center", color="white" if value > matrix.max() / 2 else "#172d43", fontsize=12)
ax.set_xticks([0, 1], ["Normal", "Suspect"])
ax.set_yticks([0, 1], ["Normal", "Attaque"])
ax.set_xlabel("Décision du modèle")
ax.set_ylabel("Étiquette réelle")
ax.set_title("Random Forest retenue : test final\n3 653 connexions distinctes", pad=16)
fig.savefig(output / "02_matrice_confusion_test.png", dpi=200)
plt.close(fig)
print("Deux figures enregistrées dans", output)
