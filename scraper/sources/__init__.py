from .base import REGISTRY, BaseSource, register  # noqa: F401
from . import adafruit, drops, freesewing, gutenberg, internet_archive, jsonld_sitemap, mediawiki, sphinx_docs, suggestions  # noqa: F401  (importing registers the parsers)
