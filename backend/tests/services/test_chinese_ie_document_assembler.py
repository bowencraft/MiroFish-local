from app.services.chinese_ie.document_assembler import ChineseGraphDocumentAssembler


def test_document_assembler_builds_event_nodes_and_evidence_edges():
    assembler = ChineseGraphDocumentAssembler()
    payload = {
        "entities": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person"}],
        "relations": [{
            "source": "person:medardo",
            "target": "title:viscount",
            "relation_type": "INHERITS",
            "fact": "梅达多继承头衔",
            "evidence_text": "梅达多继承了家族头衔。",
        }],
        "events": [{
            "id": "event:inheritance",
            "name": "继承头衔",
            "entity_type": "event",
            "evidence_text": "梅达多继承了家族头衔。",
        }],
    }

    document = assembler.build(
        graph_id="graph_demo",
        chunk_id="graph_demo_chunk_1",
        text="梅达多继承了家族头衔。",
        payload=payload,
    )

    assert any(node.entity_type == "event" for node in document.entities)
    assert document.relations[0].evidence_text == "梅达多继承了家族头衔。"
