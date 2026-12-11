"""Device preferences. Presentation and controls are separate from the player's journal."""

OPTIONS = {
    "controls_setup": {
        "mirror": ("Mirror controls", (False, True)),
        "size": ("Control size", (100, 112, 90)),
        "opacity": ("Control opacity", (80, 100, 65)),
        "reach": ("Thumb reach", ("Standard", "Inset", "Outer")),
        "aim": ("Tap aim", ("Guided", "Manual", "Assisted")),
    },
    "accessibility": {
        "flash": ("Reduce flashing", (False, True)),
        "shake": ("Screen shake", (True, False)),
        "large": ("Text size", ("Standard", "Large")),
        "quality": ("Effects", ("Full", "Low")),
        "contrast": ("High contrast", (False, True)),
    },
}
DEFAULTS = {
    key: values[0] for group in OPTIONS.values() for key, (_, values) in group.items()
}
DEFAULTS["haptics"] = False


def choices(page, prefs):
    labels = []
    for key, (name, _) in OPTIONS[page].items():
        value = prefs[key]
        label = ("On" if value else "Off") if isinstance(value, bool) else str(value)
        labels.append(
            name + "  ·  " + label + ("%" if key in ("size", "opacity") else "")
        )
    return labels


def cycle(page, label, prefs):
    for key, (name, values) in OPTIONS[page].items():
        if label.split("  ·  ")[0] == name:
            prefs[key] = values[(values.index(prefs[key]) + 1) % len(values)]
            return key
