from dataclasses import asdict, dataclass, field
import hashlib
import json


@dataclass(frozen=True)
class PreSearchCatalog:
    part_patterns: list[tuple[str, tuple[str, ...]]]
    brand_aliases: dict[str, tuple[str, ...]]
    model_aliases: dict[str, tuple[str, ...]]
    invalid_slot_tokens: set[str]
    generic_ambiguous_parts: set[str]
    needs_side: set[str]
    needs_position: set[str]
    needs_axle: set[str]
    needs_engine: set[str]
    needs_variant: set[str]
    engine_by_model: dict[str, list[str]]
    # Opcao, inicio e fim de vigencia vindos do mesmo catalogo que alimenta as
    # opcoes exibidas ao cliente.  A lista simples acima continua sendo usada
    # na apresentacao; estes dados permitem validar uma resposta textual.
    engine_options_by_model: dict[str, list[tuple[str, int | None, int | None]]] = field(
        default_factory=dict
    )
    needs_title_identity: set[str] = field(default_factory=set)
    # The source catalog is authoritative when it knows the manufacturer of a
    # model.  Older seeds can leave a model under SEM_MARCA_MAPEADA, therefore
    # this map is optional while the catalog is being enriched.
    model_brands: dict[str, tuple[str, ...]] = field(default_factory=dict)
    criteria_weights: dict[str, int] = field(default_factory=dict)
    min_score_to_search: int = 0
    min_score_to_search_by_part: dict[str, int] = field(default_factory=dict)
    part_code_patterns: tuple[str, ...] = field(default_factory=tuple)
    known_group_terms: set[str] = field(default_factory=set)
    part_family_ids: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    variant_aliases_by_model: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    family_title_patterns: dict[str, str] = field(default_factory=dict)
    ambiguous_part_aliases: set[str] = field(default_factory=set)
    unreviewed_families: set[str] = field(default_factory=set)

    def fingerprint(self) -> str:
        """Content version of the loaded catalog, including runtime DB edits."""
        def canonical(value):
            if isinstance(value, dict):
                return {key: canonical(item) for key, item in sorted(value.items())}
            if isinstance(value, set):
                return sorted((canonical(item) for item in value), key=lambda item: json.dumps(item, sort_keys=True))
            if isinstance(value, (list, tuple)):
                return [canonical(item) for item in value]
            return value
        content = json.dumps(canonical(asdict(self)), ensure_ascii=True, sort_keys=True)
        return hashlib.sha256(content.encode("utf-8")).hexdigest()
