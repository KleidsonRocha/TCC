"""Validate versioned catalog sources offline; export rules and SHA-256."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def validate_sources(root=Path('db/init')):
    errors = []
    files = [root / 'pre_search_init.sql', *sorted((root / 'csv').glob('*.csv'))]
    hashes = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}

    def rows(name, delimiter=','):
        with (root / 'csv' / name).open(encoding='utf-8-sig', newline='') as source:
            return list(csv.DictReader(source, delimiter=delimiter))

    subgroups = {(row['cd_grupo'], row['cd_subgrupo']): row['nm_subgrupo'] for row in rows('subgrupo.csv')}
    rules = rows('pre_search_part_rule.csv', ';')
    rule_pairs = set()
    matrix = []
    for row in rules:
        pair = (row['cd_grupo'], row['part_type_id'])
        if pair in rule_pairs or pair not in subgroups:
            errors.append('Regra duplicada ou familia inexistente: ' + '/'.join(pair))
        rule_pairs.add(pair)
        fields = []
        for key, value in row.items():
            if key.startswith('needs_') or key == 'is_generic':
                if value.lower() not in {'true', 'false'}:
                    errors.append('Booleano invalido em ' + key + ': ' + '/'.join(pair))
                if key.startswith('needs_') and value.lower() == 'true':
                    fields.append(key.removeprefix('needs_'))
        matrix.append(dict(group=pair[0], subgroup=pair[1], name=subgroups.get(pair),
            required=fields, generic=row['is_generic'].lower() == 'true'))
    aliases = rows('pre_search_part_alias.csv')
    alias_pairs = {(row['cd_grupo'], row['cd_subgrupo']) for row in aliases}
    unreviewed = [dict(group=pair[0], subgroup=pair[1], name=subgroups.get(pair)) for pair in sorted(alias_pairs - rule_pairs)]
    for row in aliases:
        if (row['cd_grupo'], row['cd_subgrupo']) not in subgroups or not row['alias'].strip():
            errors.append('Alias sem familia ou vazio')
    decisions = rows('pre_search_alias_decision.csv')
    keys = [row['alias_normalized'] for row in decisions]
    if len(keys) != len(set(keys)):
        errors.append('Decisoes de alias duplicadas')
    if any(not row['reason'].strip() for row in decisions):
        errors.append('Decisao de alias sem justificativa')
    concepts = rows('pre_search_family_concept.csv', ';')
    for row in concepts:
        for key, value in row.items():
            if key.startswith('needs_') or key == 'generic_ambiguous_parts':
                if value and value.lower() not in {'true', 'false'}:
                    errors.append('Booleano invalido na curadoria: ' + row['family_key'])
    # Curated overrides remain explicit rather than disappearing in an export
    # of the base ERP taxonomy.
    version = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return dict(source='db/init/pre_search_init.sql + db/init/csv', source_version=version,
        files=hashes, rules=matrix, curated_overrides=concepts,
        ambiguous_aliases=[row['alias_normalized'] for row in decisions if not row['family_key']],
        alias_count=len(aliases), decision_count=len(decisions), families_without_explicit_rules=unreviewed, errors=errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = validate_sources()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('source_version', 'alias_count', 'decision_count', 'errors')}))
    raise SystemExit(bool(report['errors']))


if __name__ == '__main__':
    main()
