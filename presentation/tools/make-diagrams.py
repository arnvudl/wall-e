# Generates the 13 animated diagrams of technique.html (parts A–M) and inserts them after each part's "En clair" block.
# Re-runnable: figures carry data-diagram-part="x" and are replaced when present. Facts come from the text of each part.
import re, sys
PAGE = 'technique.html'
n = lambda v: f'{v:g}'

def at(t, fx='pop', dur=0.5, extra=''):
    return f'data-at="{n(t)}" data-fx="{fx}" data-dur="{n(dur)}"{extra}'

def box(x, y, w, h, title, sub='', t=0, hot=False, dashed=False):
    cls = 'bx' + (' hot' if hot else '') + (' dashed' if dashed else '')
    cx = x + w / 2
    s = f'<g {at(t)}><rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="10"/>'
    if sub:
        s += f'<text class="t1" x="{cx}" y="{y + h / 2 - 3}" text-anchor="middle">{title}</text><text class="t2" x="{cx}" y="{y + h / 2 + 15}" text-anchor="middle">{sub}</text>'
    else:
        s += f'<text class="t1" x="{cx}" y="{y + h / 2 + 5}" text-anchor="middle">{title}</text>'
    return s + '</g>'

def arrow(x1, y1, x2, y2, t, dur=0.4):
    import math
    a = math.atan2(y2 - y1, x2 - x1); hx, hy = x2 - 2 * math.cos(a), y2 - 2 * math.sin(a)
    p1 = (hx - 9 * math.cos(a - .45), hy - 9 * math.sin(a - .45)); p2 = (hx - 9 * math.cos(a + .45), hy - 9 * math.sin(a + .45))
    return (f'<path class="ar" {at(t, "draw", dur)} pathLength="1" d="M{x1} {y1} L{x2} {y2}"/>'
            f'<polygon class="ah" {at(t + dur, "fade", 0.15)} points="{x2},{y2} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"/>')

def label(x, y, text, t=0, cls='t2', anchor='middle'):
    return f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}" {at(t, "fade", 0.4)}>{text}</text>'

def pipe(items, y=60, h=84, t0=0.0, step=0.9, hot=None):
    k = len(items); gap = 26; w = (720 - 2 * 8 - gap * (k - 1)) / k
    out = []; steps = []
    for i, (title, sub, text) in enumerate(items):
        x = 8 + i * (w + gap); t = t0 + i * step
        out.append(box(round(x, 1), y, round(w, 1), h, title, sub, t, hot=(hot == i)))
        if i: out.append(arrow(round(x - gap + 3, 1), y + h / 2, round(x - 3, 1), y + h / 2, t - 0.35, 0.3))
        steps.append((t, text))
    return ''.join(out), steps

FIG = {}
def fig(part, height, body, steps, caption, alt):
    FIG[part] = (height, body, steps, caption, alt)

# A
body = box(150, 150, 420, 44, 'Tapis · 4 repères ArUco de 48 mm · 4 pièces', '', 0)
b, st = pipe([('3 caméras USB', '640 × 360 · 30 images/s', 'Trois caméras filment le tapis.'), ('PC Windows', 'carte graphique NVIDIA', 'Un PC avec carte graphique fait tourner le tout.'), ('Bras SO-101', 'six moteurs', 'Le bras SO-101 agit.')], y=30, h=84, t0=1.0, step=1.1)
fig('a', 215, body + b, [(0, 'Un tapis, quatre repères, quatre pièces.')] + st, 'Ce qui compose la cellule, dans l’ordre où l’information circule.', 'Schéma : un tapis avec ses repères, trois caméras, un PC et le bras SO-101.')

# B (existing figure is adapted below)

# C
b, st = pipe([('0 · LUMIÈRE', 'correction d’éclairage', 'On corrige l’éclairage (image divisée par le fond vide).'), ('1 · CHANGEMENT', 'différence au fond', 'On repère ce qui a changé par rapport au tapis vide.'), ('2 · COULEUR', 'teinte HSV', 'La couleur dit de quelle pièce il s’agit.'), ('3 · FILTRES', 'surface, forme, zone', 'Des filtres écartent ce qui n’est pas une pièce.'), ('4 · VERDICT', 'forme, taille, conformité', 'Le verdict : forme, taille, conforme ou non.')], y=40, h=90, step=0.95)
fig('c', 170, b, st, 'La chaîne de détection : des filtres classiques, aucun réseau de neurones.', 'Schéma : cinq étapes de la détection, de la lumière au verdict.')

# D
b, st = pipe([('Position (x, y)', 'de la pièce sur le tapis', 'La vision donne la position de la pièce.'), ('Traducteur', 'polynôme de degré 2', 'Le traducteur calcule la posture à la saisie.'), ('Posture cible', 'quatre angles', 'Résultat : quatre angles du bras.'), ('Modèle appris', 'état : 6 → 10 valeurs', 'Le modèle les reçoit en plus de son état (6 → 10 valeurs).')], y=40, h=90, step=1.15)
fig('d', 170, b, st, 'Du « où est la pièce » au « comment plier le bras ».', 'Schéma : la position de la pièce devient une posture cible donnée au modèle.')

# E
b, st = pipe([('REC', 'démonstrations au bras leader', 'Un humain guide le bras leader : on enregistre.'), ('PUSH', 'Hugging Face, dépôts privés', 'Les données partent sur des dépôts privés.'), ('PREPARE', 'un épisode sur dix en test', 'On prépare le jeu, un épisode sur dix pour tester.'), ('CIBLE', 'épisodes coupés, état à 10 valeurs', 'On coupe juste après la prise.'), ('EFFACER', 'copies sans les autres pièces', 'On efface les autres pièces des images.')], y=40, h=96, step=0.95)
fig('e', 176, b, st, 'La fabrication du jeu de données, étape par étape.', 'Schéma : cinq étapes, de l’enregistrement à l’effacement des autres pièces.')

# F
inp = box(8, 20, 150, 44, '3 images', '', 0) + box(8, 76, 150, 44, 'état du bras', '', 0.15) + box(8, 132, 150, 44, 'une instruction', '', 0.3)
body = (inp + arrow(160, 42, 262, 90, 0.8, 0.3) + arrow(160, 98, 262, 98, 0.8, 0.3) + arrow(160, 154, 262, 106, 0.8, 0.3)
        + box(264, 52, 200, 92, 'SmolVLA', '≈ 450 M paramètres · vision gelée', 1.5, hot=True) + arrow(466, 98, 552, 98, 2.4, 0.3)
        + box(554, 62, 158, 72, '50 ordres', '1,67 s à 30 Hz', 2.9))
fig('f', 196, body, [(0, 'Trois images, l’état du bras et une phrase entrent.'), (1.5, 'SmolVLA, affiné par imitation (sa partie visuelle est gelée).'), (2.9, 'Il sort 50 ordres de six angles : 1,67 s de mouvement.')], 'Entrées et sortie du modèle appris.', 'Schéma : trois images, l’état et une instruction entrent dans SmolVLA, qui produit cinquante ordres.')

# G
body = ('<line class="axis" x1="40" y1="160" x2="700" y2="160"/>' + label(40, 182, '0 s', 0, anchor='start') + label(700, 182, 'temps →', 0, anchor='end')
        + '<path class="bar" ' + at(0.2, 'draw', 2.4) + ' pathLength="1" d="M40 60 L400 60"/>' + label(40, 46, 'paquet courant : 50 ordres', 0.2, anchor='start')
        + '<g ' + at(1.0, 'fade', 0.3) + '><line class="tick" x1="148" y1="40" x2="148" y2="150"/></g>' + label(156, 128, '70 % restent : on lance le calcul', 1.0, anchor='start')
        + '<path class="bar warm" ' + at(1.0, 'draw', 0.7) + ' pathLength="1" d="M148 100 L243 100"/>' + label(250, 105, 'calcul ≈ 442 ms', 1.0, anchor='start')
        + '<g ' + at(2.5, 'pop', 0.4) + '><rect class="merge" x="380" y="40" width="40" height="44" rx="6"/></g>' + label(400, 28, 'fondu', 2.5)
        + '<path class="bar" ' + at(2.7, 'draw', 2.0) + ' pathLength="1" d="M400 60 L700 60"/>' + label(700, 46, 'paquet suivant', 2.7, anchor='end'))
fig('g', 200, body, [(0.2, 'Le bras joue le paquet courant (50 ordres).'), (1.0, 'À 70 % restants, un fil calcule déjà le paquet suivant (≈ 442 ms).'), (2.5, 'Les deux paquets sont fondus au raccord, sans saut.')], 'Un modèle plus lent que la boucle à 30 Hz : le calcul se fait pendant que le bras joue.', 'Schéma : une barre de temps où le calcul du paquet suivant démarre avant la fin du paquet courant.')

# H
b1 = box(8, 20, 200, 84, 'Le modèle', 'approche et ferme la pince', 0) + arrow(210, 62, 262, 62, 0.8, 0.3) + box(264, 20, 200, 84, 'Règle calculée', '6 pas de suite (0,2 s)', 1.2, hot=True) + arrow(466, 62, 518, 62, 2.0, 0.3) + box(520, 20, 192, 84, 'Pièce tenue', 'le modèle est coupé', 2.4)
b2 = arrow(364, 106, 364, 138, 3.0, 0.3) + box(200, 140, 330, 56, 'Pince vide sous 3 pendant 12 pas : prise vide', '', 3.4) + label(364, 214, 'puis : images neuves, même pièce à moins de 6 cm, sinon on s’arrête', 4.2)
fig('h', 230, b1 + b2, [(0, 'Le modèle approche et ferme la pince.'), (1.2, 'Une règle calculée juge si la pièce est tenue (ouverture mesurée, pièce qui bloque).'), (2.4, 'Pièce tenue : le modèle est coupé.'), (3.4, 'Sinon : prise vide, on cherche la même pièce ou on s’arrête.')], 'Le modèle saisit ; un calcul décide quand c’est fini.', 'Schéma : le modèle ferme la pince, une règle calculée décide si la pièce est tenue ou si la prise est vide.')

# I
b, st = pipe([('Pièce tenue', 'le modèle se retire', 'Une fois la pièce tenue, le modèle n’intervient plus.'), ('Trajet enregistré', '108 à 144 ordres', 'Un trajet enregistré, toujours le même, est rejoué.'), ('Hauteur', '0 à 6 cm (3 par défaut)', 'La pince monte sans se déplacer de côté.'), ('Centrage', '≤ 8° par axe, 30 mm', 'Elle est centrée sur la case au lâcher.'), ('Vérification', 'une pièce dans la case', 'On vérifie qu’une pièce conforme est dans la case.')], y=40, h=96, step=0.95)
fig('i', 176, b, st, 'La dépose : un trajet rejoué, puis une vérification.', 'Schéma : cinq étapes de la dépose, de la pièce tenue à la vérification dans la case.')

# J
def msg(y, x1, x2, text, t):
    return arrow(x1, y, x2, y, t, 0.6) + label((x1 + x2) / 2, y - 8, text, t)
def band(y, text, t):
    return f'<g {at(t)}><rect class="band2" x="160" y="{y - 16}" width="400" height="32" rx="8"/><text class="t2" x="360" y="{y + 4}" text-anchor="middle">{text}</text></g>'
body = ('<line class="life" x1="140" y1="52" x2="140" y2="262"/><line class="life" x1="580" y1="52" x2="580" y2="262"/>'
        + box(80, 8, 120, 40, 'Romo', '', 0) + box(500, 8, 160, 40, 'Notre programme', '', 0)
        + msg(88, 142, 578, 'DEMANDE,forme', 0.6).replace(f'x2="578"', 'x2="578"')
        + band(138, 'RESERVE_ZONE / ZONE_OK', 1.7)
        + msg(188, 578, 142, 'FORME_PRESENTE,forme,x,y,angle', 2.8) + label(360, 204, 'après le clic d’un humain', 3.4, cls='t2 dim')
        + band(238, 'ZONE_LIBRE / ACK', 4.2))
fig('j', 275, body, [(0.6, 'Romo demande une forme.'), (1.7, 'La zone d’échange est réservée : un seul robot à la fois.'), (2.8, 'La pièce posée est mesurée, puis envoyée après le clic d’un humain.'), (4.2, 'Romo reprend la pièce et libère la zone.')], 'Le dialogue en TCP, message après message (protocole texte).', 'Schéma : échange de messages entre Romo et notre programme : demande, réservation de la zone, position de la pièce, libération.')

# K
body = (box(8, 30, 150, 70, 'Un humain', '', 0) + arrow(160, 65, 232, 65, 0.7, 0.3) + box(234, 30, 230, 70, 'Page locale', '127.0.0.1 seulement', 1.1, hot=True)
        + arrow(466, 65, 538, 65, 2.0, 0.3) + box(540, 30, 172, 70, 'Bras SO-101', '', 2.4)
        + label(350, 126, 'OFF et Pause ramènent le bras au repos, sans le mettre hors tension', 3.0)
        + f'<g {at(3.9)}><circle class="stop" cx="360" cy="172" r="22"/><text class="t1" x="396" y="177">Arrêt d’urgence : un bouton physique</text></g>')
fig('k', 205, body, [(0.7, 'Un humain règle tout en direct depuis une page locale.'), (2.0, 'Rien ne bouge sans son accord.'), (3.0, 'OFF et Pause ramènent le bras au repos.'), (3.9, 'L’arrêt d’urgence reste physique.')], 'Ce que l’humain voit et ce qu’il peut arrêter.', 'Schéma : un humain, la page de contrôle locale, le bras, et le bouton d’arrêt d’urgence physique.')

# L
b, st = pipe([('Détection', '25 / 25 pièces reconnues', 'Détection : 25 pièces sur 25 reconnues (même lumière).'), ('Traducteur', '1,65° à 7,92° d’erreur', 'Traducteur : de 1,65° à 7,92° sur des zones jamais vues.'), ('Modèle', '442 ms pour 50 ordres', 'Modèle : 442 ms (médiane) pour 50 ordres.')], y=30, h=84, step=1.0)
body = b + '<g ' + at(3.3) + '><rect class="bx dashed" x="150" y="146" width="420" height="52" rx="10"/><text class="t1" x="360" y="177" text-anchor="middle">Réussite sur le bras : non mesurée</text></g>'
fig('l', 215, body, st + [(3.3, 'Aucun taux de réussite n’est encore mesuré sur le bras.')], 'Ce qui est mesuré en haut, ce qui ne l’est pas encore en bas.', 'Schéma : trois mesures réalisées, et une case en pointillés pour le taux de réussite sur le bras, non mesuré.')

# M
refs = [('SmolVLA', '2025'), ('LeRobot', 'bibliothèque'), ('Flow Matching', '2023'), ('Real-Time Chunking', '2025'), ('ACT', '2023')]
body = ''.join(box(8 + i * 143, 50, 128, 76, a, b_, 0.3 + i * 0.7, hot=(i == 0)) for i, (a, b_) in enumerate(refs))
fig('m', 170, body, [(0.3, 'Le modèle SmolVLA et la bibliothèque LeRobot.'), (1.7, 'La génération des gestes : le flow matching.'), (3.1, 'Le temps réel par paquets et l’idée de paquets d’actions (ACT).')], 'Les cinq travaux publiés cités dans les références.', 'Schéma : cinq travaux publiés sur lesquels le projet s’appuie.')

def figure(part, height, body, steps, caption, alt):
    lis = ''.join(f'<li data-at="{n(t)}"><b>{i + 1}</b> {txt}</li>' for i, (t, txt) in enumerate(steps))
    return (f'<figure class="dg rv" data-diagram data-diagram-part="{part}">'
            f'<svg viewBox="0 0 720 {height}" role="img" aria-label="{alt}">{body}</svg>'
            f'<ol class="dg-steps">{lis}</ol><figcaption>{caption}</figcaption></figure>')

html = open(PAGE, encoding='utf-8').read()
html = re.sub(r'<figure class="dg rv" data-diagram data-diagram-part="[a-m]">.*?</figure>\n?', '', html, flags=re.S)
for part, args in FIG.items():
    m = re.search(rf'(<section class="block[^"]*" id="{part}".*?<div class="clair rv">.*?</div>\n?)', html, flags=re.S)
    assert m, part
    html = html[:m.end()] + figure(part, *args) + '\n' + html[m.end():]
open(PAGE, 'w', encoding='utf-8').write(html)
print('ok', len(FIG))
