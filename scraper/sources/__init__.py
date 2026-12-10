from .base import REGISTRY, BaseSource, register  # noqa: F401
from . import adafruit, drops, gutenberg, internet_archive, jsonld_sitemap, mediawiki  # noqa: F401  (importing registers the parsers)
