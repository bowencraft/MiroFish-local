from app.services.chinese_ie.candidate_extractors import PaddleUICandidateExtractor


class _FakeTaskflow:
    def __call__(self, text):
        assert text == "梅达多继承了泰拉尔巴家族的头衔。"
        return [{
            "人物": [{"text": "梅达多"}, {"text": "阿达尔达"}],
            "组织": [{"text": "泰拉尔巴家族"}],
            "地点": [{"text": "泰拉尔巴"}],
            "事件": [{"text": "继承头衔"}],
        }]


def test_paddle_uie_extractor_returns_entities_and_event_candidates(monkeypatch):
    monkeypatch.setattr(
        "app.services.chinese_ie.candidate_extractors._build_taskflow",
        lambda *args, **kwargs: _FakeTaskflow(),
    )
    extractor = PaddleUICandidateExtractor(model_name="uie-nano", task_path="/tmp/mirofish-uie")

    result = extractor.extract("梅达多继承了泰拉尔巴家族的头衔。", {"entity_types": [], "edge_types": []})

    assert {item["name"] for item in result["entities"]} >= {"梅达多", "泰拉尔巴家族"}
    assert result["events"][0]["name"] == "继承头衔"


def test_paddle_candidates_include_relation_hints(monkeypatch):
    monkeypatch.setattr(
        "app.services.chinese_ie.candidate_extractors._build_taskflow",
        lambda *args, **kwargs: _FakeTaskflow(),
    )
    extractor = PaddleUICandidateExtractor(model_name="uie-nano", task_path="/tmp/mirofish-uie")
    ontology = {
        "entity_types": [{"name": "person"}, {"name": "organization"}],
        "edge_types": [
            {"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "organization"},
        ],
    }

    result = extractor.extract("梅达多继承了泰拉尔巴家族的头衔。", ontology)

    assert result["relation_candidates"][0]["relation_type"] == "INHERITS"
