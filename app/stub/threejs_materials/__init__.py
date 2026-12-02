"""Platzhalter für die App: build123d importiert das Paket nur für glTF-Materialien,
die der Konfigurator nicht braucht. Das echte Paket wäre 90 MB groß."""


class PbrProperties:  # noqa: D101
    def __init__(self, *a, **k):
        pass


def inject_materials(*a, **k):  # noqa: D103
    return None
