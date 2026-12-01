"""Shared supported city identifiers and normalization for quebec_gisoo."""


SUPPORTED_CITIES = (
    'gatineau',
    'trois_rivieres',
    'saint_jerome',
)


def normalize_city_name(city_name):
    """Return a supported city identifier, rejecting missing or invalid input."""
    if city_name is None:
        raise ValueError('city_name is required.')
    if not isinstance(city_name, str):
        raise TypeError('city_name must be a string.')

    normalized_city_name = city_name.strip().lower()
    if not normalized_city_name:
        raise ValueError('city_name is required.')
    if normalized_city_name not in SUPPORTED_CITIES:
        raise ValueError(
            f'Unsupported city_name: {normalized_city_name}. '
            f'Supported cities: {", ".join(SUPPORTED_CITIES)}.')
    return normalized_city_name
