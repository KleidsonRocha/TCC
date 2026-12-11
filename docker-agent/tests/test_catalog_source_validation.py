from scripts.catalog.validate_catalog_sources import validate_sources


def test_versioned_catalog_has_valid_rule_references_and_explicit_ambiguities():
    report = validate_sources()
    assert report['errors'] == []
    assert len(report['rules']) > 300
    assert {'burrinho', 'cebolao'} <= set(report['ambiguous_aliases'])
    assert len(report['source_version']) == 64
