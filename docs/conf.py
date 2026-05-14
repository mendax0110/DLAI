# Sphinx configuration for DLAI documentation.

project = "DLAI"
author = "DLAI Contributors"
copyright = "2026, DLAI Contributors"  # noqa: A001
release = "0.1.0"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "myst_parser",
]

# Napoleon settings (Google / NumPy style docstrings)
napoleon_google_docstring = True
napoleon_numpy_docstring = True

# Autodoc defaults
autodoc_member_order = "bysource"
autodoc_typehints = "description"
autosummary_generate = True

# MyST (Markdown) support
source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

# Intersphinx mapping
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
}

# HTML output
html_theme = "furo"
html_title = "DLAI Documentation"

# Exclude build artefacts
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]
