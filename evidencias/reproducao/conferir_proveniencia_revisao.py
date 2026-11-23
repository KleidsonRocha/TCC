"""Check the declared qualitative participation separately from the AI rubrics."""
from pathlib import Path
import json
import zipfile


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify(evidence=None):
    evidence = Path(evidence) if evidence is not None else Path(__file__).resolve().parents[1]
    record = read(evidence / "documentacao_recebida/REGISTRO_DA_REVISAO_PROFISSIONAL.json")
    audit = read(evidence / "documentacao_recebida/AUDITORIA_DA_REVISAO.json")
    assert record["schema_version"] == 2, "Registro anterior sem reconciliação"
    assert record["reported_human_professionals"] == 3, "Contagem declarada difere do artigo"
    assert len(record["professionals"]) == 3
    assert record["individual_reports_preserved"] is False
    assert record["full_case_review_documented"] is False
    assert record["individual_scores_linked_to_the_three_exported_rubrics"] is False
    assert record["rubrics"]["human_professional_evaluations"] is False
    assert record["rubrics"]["independent"] is False
    assert "perfis fictícios" in record["rubrics"]["origin"]
    assert "inspecionadas pelo autor" in record["rubrics"]["origin"]
    for person in record["professionals"]:
        assert person["cases_reviewed_documented"] is None, "Cobertura individual indevidamente atribuída"
        assert person["individual_activity_documented"] is None
    additional = record["professionals"][2]
    assert additional["area_declared"] is None
    assert additional["experience_years_declared"] is None
    info = audit["author_additional_information"]
    assert info["reported_human_professionals"] == record["reported_human_professionals"]
    assert info["participation_type"] == record["participation_type"]
    assert info["full_case_review_documented"] is False
    assert info["individual_scores_linked_to_exported_classifications"] is False
    assert audit["archive_provenance"]["human_reviewer_count"] == 0
    assert audit["archive_provenance"]["independent_reviewers"] is False
    assert len(audit["received_perspectives"]) == 3
    assert all(p["declared_simulation"] for p in audit["received_perspectives"])
    assert all(p["methodology"]["human_review"] is False for p in audit["received_perspectives"])
    with zipfile.ZipFile(evidence / "02_rubricas.zip") as archive:
        personas = json.loads(archive.read("personas.json").decode("utf-8-sig"))
        assert {p["id"] for p in personas["profiles"]} == {p["id"] for p in audit["received_perspectives"]}
        assert archive.read("metricas_por_configuracao.json") == (evidence / "rubricas/metricas_por_configuracao.json").read_bytes()
    canonical = (evidence / "METODOLOGIA_DA_REVISAO.md").read_text(encoding="utf-8")
    assert "perfis\nfictícios" in canonical or "perfis fictícios" in canonical
    assert "não são avaliações dos profissionais" in canonical
    assert "conforme declaração do autor" in canonical.lower()
    return {
        "declared_qualitative_participants": 3,
        "individual_professional_reports_preserved": False,
        "individual_case_coverage_documented": False,
        "ai_rubric_perspectives": 3,
        "human_authors_of_archived_rubric_scores": 0,
        "archived_rubric_metrics_unchanged": True,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
