import sys
import importlib

from flask import Flask

from app.services.graph_entity_reader import EntityNode, FilteredEntities

sys.modules.pop("app.api.simulation", None)
simulation_api = importlib.import_module("app.api.simulation")
simulation_bp = simulation_api.simulation_bp


def test_entities_route_uses_local_reader_without_zep_api_key(monkeypatch):
    app = Flask(__name__)
    app.register_blueprint(simulation_bp, url_prefix="/api/simulation")
    client = app.test_client()

    monkeypatch.setattr(
        simulation_api.GraphEntityReader,
        "filter_defined_entities",
        lambda self, graph_id, defined_entity_types=None, enrich_with_edges=True: FilteredEntities(
            entities=[
                EntityNode(
                    uuid="n1",
                    name="梅达多",
                    labels=["Entity", "person"],
                    summary="",
                    attributes={},
                )
            ],
            entity_types={"person"},
            total_count=1,
            filtered_count=1,
        ),
    )

    response = client.get("/api/simulation/entities/graph_demo")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["filtered_count"] == 1
    assert payload["data"]["entities"][0]["name"] == "梅达多"
