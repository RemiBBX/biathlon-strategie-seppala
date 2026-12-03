"""Style commun des graphiques (palette validée daltonisme, axes discrets).

Règles : Seppälä toujours dans la même couleur d'accent, le reste du peloton
en gris, un seul axe y par graphique, texte en encre neutre.
"""

import matplotlib.pyplot as plt

from biathlon.load import OUTPUTS

ATHLETE = "#257de0"   # Seppälä (bleu, catégorie 1)
COMPARE = "#f47230"   # groupe de comparaison mis en avant (orange, catégorie 2)
SECOND = "#00b894"    # 3e série si besoin (aqua, catégorie 3)
FIELD = "#b3b3b3"     # reste du peloton
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"

FIG_DIR = OUTPUTS / "figures"


def set_style() -> None:
    plt.rcParams.update({
        "figure.figsize": (11, 5.5),
        "figure.dpi": 110,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT_2,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlecolor": TEXT,
        "axes.titlelocation": "left",
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": TEXT_2,
        "ytick.color": TEXT_2,
        "legend.frameon": False,
        "lines.linewidth": 2,
        "font.size": 10.5,
    })


def save(fig, name: str) -> None:
    """Enregistre la figure dans outputs/figures/ pour la présentation."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.png", bbox_inches="tight", dpi=150)
