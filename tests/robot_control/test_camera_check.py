from robot_control.modes.camera_check import align_key_action, align_summary


def test_keys_of_the_view_by_view_alignment():
    assert align_key_action(13) == "valider"  # Enter
    assert align_key_action(10) == "valider"
    assert align_key_action(ord("n")) == "passer"
    assert align_key_action(ord("o")) == "affichage"
    assert align_key_action(ord("q")) == "quitter"
    assert align_key_action(27) == "quitter"  # Esc
    assert align_key_action(255) is None  # no key pressed


def test_summary_lists_every_view_and_what_happened():
    text = align_summary(
        ["globale", "gauche", "droite"],
        {"globale": ("validée", "proche"), "gauche": ("passée", "pas d'image")},
    )
    assert "globale : validée (dernier statut : proche)" in text
    assert "gauche : passée (dernier statut : pas d'image)" in text
    assert "droite : pas vue" in text
