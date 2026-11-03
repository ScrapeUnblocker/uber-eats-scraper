"""Errors raised by the scraper."""

from __future__ import annotations


class UberEatsError(Exception):
    """Base class for scraper errors."""


class NotFoundError(UberEatsError):
    """Uber Eats has no page at that URL (HTTP 404): an unknown store, item, city or slug."""


class ParseError(UberEatsError):
    """A response was not the Uber Eats page the scraper expected."""


class InputError(UberEatsError, ValueError):
    """A store reference, city slug or country code could not be turned into a URL."""
