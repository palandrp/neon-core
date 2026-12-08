"""Optional product-declared runtime component metadata (Core API v1)."""


def component_versions(product):
    """Return public version records only, with no product-specific dependencies."""
    entries = getattr(product, 'COMPONENT_VERSIONS', ())
    if not isinstance(entries, (tuple, list)):
        raise ValueError('COMPONENT_VERSIONS must be a sequence.')
    result = []
    names = set()
    for entry in entries:
        if not isinstance(entry, dict) or not {'name', 'version'} <= entry.keys():
            raise ValueError('Component metadata requires name and version.')
        name, version = entry['name'], entry['version']
        if (not isinstance(name, str) or not name.strip() or len(name) > 64 or
                not isinstance(version, str) or not version.strip() or len(version) > 64 or
                name.casefold() in names | {'product', 'core'}):
            raise ValueError('Invalid or duplicate component identity.')
        names.add(name.casefold())
        record = {'name': name, 'version': version}
        for key in ('api', 'schema_version'):
            if key in entry:
                value = entry[key]
                if type(value) is not int or value < 1:
                    raise ValueError('Invalid component contract version.')
                record[key] = value
        result.append(record)
    return result
