from app.services.graph_product.build_product import GraphBuildProduct
from app.services.graph_product.models import GraphBuildRequest, GraphBuildProductResult


class _FakePipeline:
    def build_graph_document(self, request):
        assert request.graph_id == "graph_demo"
        return {"nodes": [{"id": "person:1"}], "edges": []}


class _FakeIngestion:
    def persist_graph_document(self, graph_id, graph_name, graph_document, ontology):
        assert graph_name == "Demo Graph"
        assert ontology == {"entity_types": [], "edge_types": []}
        return GraphBuildProductResult(
            graph_id=graph_id,
            graph_name=graph_name,
            node_count=len(graph_document["nodes"]),
            edge_count=len(graph_document["edges"]),
            chunks_processed=1,
            warnings=[],
        )


def test_build_product_uses_pipeline_then_ingestion():
    product = GraphBuildProduct(
        extraction_pipeline=_FakePipeline(),
        ingestion_service=_FakeIngestion(),
    )
    request = GraphBuildRequest(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        text="梅达多继承了家族头衔。",
        ontology={"entity_types": [], "edge_types": []},
        chunk_size=3000,
        chunk_overlap=200,
    )

    result = product.build(request)

    assert result.graph_id == "graph_demo"
    assert result.node_count == 1
