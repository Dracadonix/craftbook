from .base import REGISTRY, BaseSource, register  # noqa: F401
from . import adafruit, jsonld_sitemap, mediawiki  # noqa: F401  (importing registers the parsers)
