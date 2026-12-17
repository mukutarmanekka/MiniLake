from minilake.catalog import Catalog


def test_empty_catalog_summary(settings) -> None:
    assert Catalog(settings.catalog).summary() == []
