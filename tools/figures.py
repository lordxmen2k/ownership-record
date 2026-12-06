"""Figures for the Ownership Record paper.

Each function returns an HTML fragment to be inlined into the document body.
Charts are generated as SVG with matplotlib and inlined as markup, so the PDF
stays vector, needs no image assets, and rebuilds from this repository alone.
"""

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ACCENT = "#1d4a63"
WARM = "#8a8378"
BROKEN = "#9b3d3d"
INK = "#1a1a1a"
SAND = "#e9e4da"
PALE = "#c98f8f"
BAND = "#f2e7dc"

matplotlib.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Bitstream Charter", "Charter", "DejaVu Serif"],
        "font.size": 8.5,
        "axes.edgecolor": WARM,
        "axes.linewidth": 0.6,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": WARM,
        "ytick.color": WARM,
        "xtick.major.width": 0.5,
        "ytick.major.width": 0.5,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "svg.fonttype": "none",
        "figure.dpi": 100,
    }
)


def _svg(fig, salt):
    matplotlib.rcParams["svg.hashsalt"] = salt
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    text = buf.getvalue()
    i = text.find("<svg")
    return text[i:] if i >= 0 else text


def _figure(body, caption):
    return (
        "<figure>"
        + body
        + "<figcaption><b>Figure</b> "
        + caption
        + "</figcaption></figure>"
    )


def _despine(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def exposure():
    fig, ax = plt.subplots(figsize=(5.9, 1.95))
    y = [1, 0]
    unexposed = [14.1, 12.9]
    migratable = [3.7, 0.0]
    irreducible = [2.3, 0.0]
    unsplit = [0.0, 7.19]

    ax.barh(y, unexposed, color=SAND, height=0.42, label="not exposed")
    ax.barh(y, migratable, left=unexposed, color=ACCENT, height=0.42,
            label="exposed, migratable")
    left2 = [a + b for a, b in zip(unexposed, migratable)]
    ax.barh(y, irreducible, left=left2, color=BROKEN, height=0.42,
            label="exposed, irreducible")
    left3 = [a + b for a, b in zip(left2, irreducible)]
    ax.barh(y, unsplit, left=left3, color=PALE, height=0.42,
            label="exposed, split not published")

    ax.set_yticks(y)
    ax.set_yticklabels(["arXiv:2606.14484", "ChainQuery"])
    ax.set_xlim(0, 23.4)
    ax.set_xlabel("Bitcoin supply (million BTC)")
    ax.text(20.5, 1, "30%", va="center", ha="left", fontsize=8.5, color=INK)
    ax.text(20.5, 0, "35.7%", va="center", ha="left", fontsize=8.5, color=INK)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.42), ncol=2,
              frameon=False, fontsize=7.8, handlelength=1.2)
    _despine(ax)
    return _figure(
        _svg(fig, "fig1"),
        "1. Bitcoin supply by quantum exposure. The two published estimates "
        "disagree, and the disagreement is about how P2PK outputs are counted. "
        "arXiv:2606.14484 puts exposed supply at about 6.0 million BTC, of which "
        "about 2.3 million are irreducible; ChainQuery puts it at 7,185,508 BTC "
        "at block 978,978 and does not publish the irreducible split. "
        "Sources: [1], [2].",
    )


def chains():
    fig, ax = plt.subplots(figsize=(5.9, 1.5))
    xs = [600000, 12000, 400]
    ys = [33.0, 57.5, 100.0]
    err = [[3.0, 7.5, 0.0], [3.0, 7.5, 0.0]]

    ax.errorbar(xs, ys, yerr=err, fmt="o", color=ACCENT, ecolor=ACCENT,
                elinewidth=0.9, capsize=3, markersize=6)
    ax.set_xscale("log")
    ax.set_xticks([400, 12000, 600000])
    ax.set_xticklabels(["400 ms", "12 s", "10 min"])
    ax.set_xlabel("confirmation latency")
    ax.set_ylabel("supply exposed at rest (%)", rotation=0, ha="right",
                  va="center", labelpad=6)
    ax.set_yticks([0, 50, 100])
    ax.set_ylim(0, 118)
    ax.set_xlim(150, 1600000)

    for name, x, y, dx, dy in (
        ("Bitcoin", 600000, 33.0, -8, 10),
        ("Ethereum", 12000, 57.5, 10, 6),
        ("Solana", 400, 100.0, 12, -4),
    ):
        ax.annotate(name, (x, y), textcoords="offset points",
                    xytext=(dx, dy), fontsize=8.5, color=INK,
                    ha="right" if dx < 0 else "left")

    ax.annotate("faster settlement, more exposure at rest", (0.5, 0.17),
                xycoords="axes fraction", ha="center", fontsize=8,
                style="italic", color=WARM)
    _despine(ax)
    return _figure(
        _svg(fig, "fig2"),
        "2. At-rest exposure against confirmation latency. The chains that "
        "settle fastest expose every public key at rest, which is why a format "
        "encoding Bitcoin's assumptions misstates risk elsewhere. Bitcoin is "
        "plotted at 30 to 36 percent to span both published estimates. "
        "Sources: [1], [2], [3], [4].",
    )


def lifecycle():
    stages = [
        ("1", "Build",
         "Record the claim, the assets, the controlling keys and a fresh "
         "256-bit nonce."),
        ("2", "Bind",
         "Hash the signature-free body. Each key signs a message carrying that "
         "hash, its chain and its own key."),
        ("3", "Anchor",
         "Publish the 32-byte commitment in a public ordering. The medium "
         "stays outside the record."),
        ("4", "Hold",
         "Keep the record private. Store the anchor receipt, including block "
         "height, separately."),
        ("5", "Reveal",
         "On dispute, show the record and the receipt. The verifier recomputes "
         "everything."),
    ]
    body = '<div class="flow">'
    for i, (n, title, text) in enumerate(stages):
        if i:
            body += '<div class="arrow">&rarr;</div>'
        body += (
            '<div class="stage"><div class="n">'
            + n + " &middot; " + title
            + '</div><div class="t">' + text + "</div></div>"
        )
    body += "</div>"
    body += (
        '<div class="flow-note">Nothing is moved and nothing is revealed until '
        "the record is used. The anchor commits to the record, so a locator "
        "inside the record would be circular.</div>"
    )
    return _figure(
        body,
        "3. The five stages of an Ownership Record.",
    )


def asymmetry():
    fig, ax = plt.subplots(figsize=(5.9, 1.95))
    tq = 2038
    anchor_y, sig_y = 1.0, 0.0

    ax.axvspan(2035, 2040, color=BAND, zorder=0)

    # Each track is solid while the evidence holds and faint once it does not.
    ax.plot([2026, 2045], [anchor_y, anchor_y], color=ACCENT, lw=2.6,
            solid_capstyle="butt")
    ax.plot([2026, tq], [sig_y, sig_y], color=BROKEN, lw=2.6,
            solid_capstyle="butt")
    ax.plot([tq, 2045], [sig_y, sig_y], color=PALE, lw=2.6,
            linestyle=(0, (1, 2.2)), solid_capstyle="butt")
    ax.plot([tq, tq], [sig_y - 0.17, sig_y + 0.17], color=BROKEN, lw=0.9)
    ax.plot([2026, 2026], [sig_y, anchor_y], color=WARM, lw=0.6,
            linestyle=(0, (1, 2.2)))

    ax.set_xlim(2026, 2045)
    ax.set_ylim(-0.62, 1.78)
    ax.set_yticks([sig_y, anchor_y])
    ax.set_yticklabels(["signature", "anchored\ncommitment"])
    ax.set_xticks([2026, 2030, 2035, 2040, 2045])
    ax.set_xlabel("year")

    for x, y, word, colour in (
        (2029.5, anchor_y, "holds", ACCENT),
        (2042.5, anchor_y, "holds", ACCENT),
        (2029.5, sig_y, "holds", BROKEN),
        (2042.5, sig_y, "forgeable", BROKEN),
    ):
        ax.annotate(word, (x, y), textcoords="offset points", xytext=(0, 7),
                    fontsize=7.8, color=colour, ha="center")

    ax.annotate("illustrative CRQC window", (2037.5, 1.74),
                fontsize=7.8, color=WARM, ha="center", va="top", style="italic")
    ax.annotate("record created and anchored", (2026.4, -0.42),
                fontsize=7.8, color=WARM, ha="left", va="center")

    _despine(ax)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    return _figure(
        _svg(fig, "fig4"),
        "4. Schematic, not to scale. Each track is solid while the evidence "
        "holds and faint once it does not. The signature inside the record "
        "becomes forgeable once a cryptographically relevant quantum computer "
        "exists, so its evidentiary value falls to zero; the anchored "
        "commitment does not, because no commitment can be inserted into a "
        "block that has already been mined. The shaded band is an illustrative "
        "window rather than a forecast: one survey puts the probability of "
        "such a machine at roughly one in six by 2035 and about 30 percent by "
        "2040 [1].",
    )


def sizes():
    fig, ax = plt.subplots(figsize=(5.9, 2.35))
    names = [
        "SLH-DSA-SHA2-128s",
        "ML-DSA-87",
        "ML-DSA-65",
        "ML-DSA-44",
        "Falcon-1024",
        "Falcon-512",
        "secp256k1 ECDSA",
    ]
    vals = [7856, 4627, 3309, 2420, 1271, 655, 70]
    y = list(range(len(names)))

    ax.barh(y, vals, color=ACCENT, height=0.55)
    ax.axvline(32, color=BROKEN, lw=1.0, linestyle="--")
    ax.set_xscale("log")
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlabel("signature size (bytes, log scale)")
    ax.set_xlim(20, 12000)
    ax.set_ylim(-1.5, 6.6)
    ax.annotate("anchored commitment: 32 bytes", (32, -0.9),
                textcoords="offset points", xytext=(6, 0), fontsize=7.8,
                color=BROKEN, va="center", ha="left")

    for name, v, yy in zip(names, vals, y):
        ax.text(v * 1.08, yy, str(v), va="center", ha="left",
                fontsize=7.8, color=INK)

    _despine(ax)
    return _figure(
        _svg(fig, "fig5"),
        "5. Signature sizes against the 32-byte anchored commitment. A "
        "post-quantum signature does not fit a small data carrier, which is why "
        "the anchor carries only a commitment. Source: [37].",
    )


FIGURES = {
    "exposure": exposure,
    "chains": chains,
    "lifecycle": lifecycle,
    "asymmetry": asymmetry,
    "sizes": sizes,
}
