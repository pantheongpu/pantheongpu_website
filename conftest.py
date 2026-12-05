"""pytest start-up: the benchmark assets are build output, so make sure they exist before any test reads them."""

from website_utils.ensure_generated_data import ensure_generated_data


def pytest_sessionstart(session):
    ensure_generated_data()
